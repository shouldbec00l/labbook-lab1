"""HTTP-адаптер (транспорт) над BookingService. Доменна логіка тут не живе."""
import json, re
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from itertools import count
from ..adapters.memory import InMemoryScheduleRepository
from ..domain import (DomainError, InvalidTimeSlot, BookingOverlap, EquipmentUnavailable,
                      InvalidStateTransition, BookingNotFound)
from .service import BookingService, EquipmentNotFound

COLLECTION = re.compile(r"^/equipment/([^/]+)/bookings$")
ITEM = re.compile(r"^/equipment/([^/]+)/bookings/([^/]+)$")
STATUSES = {"cancelled", "completed", "no_show"}


def booking_to_json(equipment_id: str, b) -> dict:
    """Серіалізація ресурсу Booking (контракт відповіді)."""
    return {"id": b.id.value, "equipment_id": equipment_id, "user_id": b.user_id.value,
            "start": b.slot.start.isoformat(), "end": b.slot.end.isoformat(), "status": b.status.value}


class BadRequest(Exception):
    pass


def _error(status, code, message):
    return status, {}, {"error": {"code": code, "message": message}}


def _parse_dt(value, field):
    if not isinstance(value, str):
        raise BadRequest(f"поле {field} має бути рядком ISO 8601")
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise BadRequest(f"поле {field}: некоректний формат дати й часу") from None


def _json_body(raw: bytes | None) -> dict:
    try:
        body = json.loads(raw or b"")
    except (ValueError, UnicodeDecodeError):
        raise BadRequest("тіло запиту не є коректним JSON") from None
    if not isinstance(body, dict):
        raise BadRequest("тіло запиту має бути JSON-об'єктом")
    return body


def handle(service: BookingService, method: str, path: str, raw: bytes | None = None):
    """Чиста функція маршрутизації: (статус, заголовки, JSON-тіло). Не залежить від сокетів."""
    try:
        m = COLLECTION.match(path)
        if m:
            eid = m.group(1)
            if method == "POST":
                body = _json_body(raw)
                user_id = body.get("user_id")
                if not isinstance(user_id, str) or not user_id:
                    raise BadRequest("поле user_id обов'язкове (непорожній рядок)")
                for f in ("start", "end"):
                    if f not in body:
                        raise BadRequest(f"поле {f} обов'язкове")
                b = service.create(eid, user_id, _parse_dt(body["start"], "start"), _parse_dt(body["end"], "end"))
                return 201, {"Location": f"/equipment/{eid}/bookings/{b.id.value}"}, booking_to_json(eid, b)
            if method == "GET":
                return 200, {}, [booking_to_json(eid, b) for b in service.list(eid)]
            return _error(405, "method_not_allowed", method)
        m = ITEM.match(path)
        if m:
            eid, bid = m.groups()
            if method == "GET":
                return 200, {}, booking_to_json(eid, service.get(eid, bid))
            if method == "PATCH":
                body = _json_body(raw)
                if body.get("status") not in STATUSES:
                    raise BadRequest("поле status має бути одним із: " + ", ".join(sorted(STATUSES)))
                return 200, {}, booking_to_json(eid, service.change_status(eid, bid, body["status"]))
            return _error(405, "method_not_allowed", method)
        return _error(404, "not_found", path)
    except BadRequest as e:
        return _error(400, "invalid_request", str(e))
    except InvalidTimeSlot as e:
        return _error(400, "invalid_request", str(e))
    except EquipmentNotFound as e:
        return _error(404, "equipment_not_found", str(e))
    except BookingNotFound as e:
        return _error(404, "booking_not_found", str(e))
    except BookingOverlap as e:
        return _error(409, "booking_overlap", str(e))
    except EquipmentUnavailable as e:
        return _error(409, "equipment_unavailable", str(e))
    except InvalidStateTransition as e:
        return _error(409, "invalid_state_transition", str(e))
    except DomainError as e:                       # будь-яке інше порушення правил домену
        return _error(409, "invalid_state_transition", str(e))


def make_handler(service):
    class Handler(BaseHTTPRequestHandler):
        def _do(self):
            n = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(n) if n else None
            status, headers, body = handle(service, self.command, self.path.split("?")[0], raw)
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            for k, v in headers.items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(data)
        do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _do

        def log_message(self, *args):
            pass
    return Handler


def build_service(clock=None, equipment=(("microscope-1", False), ("spectrometer-1", True))) -> BookingService:
    ids = count(1)
    svc = BookingService(InMemoryScheduleRepository(),
                         clock or (lambda: datetime.now(timezone.utc)), lambda: f"bk-{next(ids)}")
    for eid, maint in equipment:
        svc.register_equipment(eid, maint)
    return svc


def make_server(service, host="127.0.0.1", port=0) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), make_handler(service))
