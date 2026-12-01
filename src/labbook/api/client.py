"""Невеликий клієнт API (споживач контракту). Залежить лише від полів, які реально використовує."""
import json, urllib.request, urllib.error
from dataclasses import dataclass


class ApiError(Exception):
    def __init__(self, status, code, message):
        super().__init__(f"{status} {code}: {message}")
        self.status, self.code, self.message = status, code, message


@dataclass(frozen=True)
class BookingView:
    id: str
    status: str
    start: str
    end: str


def _view(d: dict) -> BookingView:
    # «толерантний читач»: зайві поля ігноруються, обов'язкові поля читаються явно
    return BookingView(id=d["id"], status=d["status"], start=d["start"], end=d["end"])


class BookingClient:
    def __init__(self, base_url: str, timeout: float = 5.0):
        self.base, self.timeout = base_url.rstrip("/"), timeout

    def _call(self, method, path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return json.loads(r.read() or b"null")
        except urllib.error.HTTPError as e:
            err = json.loads(e.read() or b"{}").get("error", {})
            raise ApiError(e.code, err.get("code", "unknown"), err.get("message", "")) from None

    def create_booking(self, equipment_id, user_id, start, end) -> BookingView:
        return _view(self._call("POST", f"/equipment/{equipment_id}/bookings",
                                {"user_id": user_id, "start": start, "end": end}))

    def get_booking(self, equipment_id, booking_id) -> BookingView:
        return _view(self._call("GET", f"/equipment/{equipment_id}/bookings/{booking_id}"))

    def list_bookings(self, equipment_id) -> list[BookingView]:
        return [_view(d) for d in self._call("GET", f"/equipment/{equipment_id}/bookings")]

    def change_status(self, equipment_id, booking_id, status) -> BookingView:
        return _view(self._call("PATCH", f"/equipment/{equipment_id}/bookings/{booking_id}", {"status": status}))
