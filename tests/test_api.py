import json, urllib.request, urllib.error
import pytest
from conftest import S, E, validate_schema, SPEC

COL = "/equipment/microscope-1/bookings"
COL_T = "/equipment/{equipment_id}/bookings"
ITEM_T = "/equipment/{equipment_id}/bookings/{booking_id}"
BODY = {"user_id": "u1", "start": S, "end": E}


def create(call, body=BODY):
    return call("POST", COL, body)


# --- успішний сценарій ---
def test_create_returns_201_location_and_schema(call):
    st, h, b = create(call)
    assert st == 201 and h["Location"] == f"{COL}/bk-1"
    assert b["status"] == "confirmed" and b["equipment_id"] == "microscope-1"
    validate_schema(COL_T, "post", 201, b)


def test_full_scenario_create_read_change_status(call):
    _, h, b = create(call)
    st, _, got = call("GET", h["Location"])
    assert st == 200 and got == b
    validate_schema(ITEM_T, "get", 200, got)
    st, _, done = call("PATCH", h["Location"], {"status": "completed"})
    assert st == 200 and done["status"] == "completed"
    validate_schema(ITEM_T, "patch", 200, done)
    assert call("GET", h["Location"])[2]["status"] == "completed"


def test_list_bookings(call):
    assert call("GET", COL)[2] == []
    create(call)
    st, _, lst = call("GET", COL)
    assert st == 200 and len(lst) == 1
    validate_schema(COL_T, "get", 200, lst)


def test_cancel_frees_slot(call):
    _, h, _ = create(call)
    call("PATCH", h["Location"], {"status": "cancelled"})
    assert create(call)[0] == 201


# --- некоректні дані: 400 ---
@pytest.mark.parametrize("body", [
    {}, {"user_id": "u1", "start": S}, {"user_id": "", "start": S, "end": E},
    {"user_id": 5, "start": S, "end": E}, {"user_id": "u1", "start": "завтра", "end": E},
    {"user_id": "u1", "start": 12, "end": E},
    {"user_id": "u1", "start": "2026-12-01T10:00:00", "end": "2026-12-01T11:00:00"},   # без часової зони
    {"user_id": "u1", "start": E, "end": S},                                          # кінець раніше початку
    {"user_id": "u1", "start": S, "end": "2026-12-01T10:05:00+00:00"},                # менше 15 хв
    {"user_id": "u1", "start": "2026-12-01T06:00:00+00:00", "end": "2026-12-01T07:00:00+00:00"},  # у минулому
])
def test_create_invalid_input_400(call, body):
    st, _, b = create(call, body)
    assert st == 400 and b["error"]["code"] == "invalid_request"
    validate_schema(COL_T, "post", 400, b)


@pytest.mark.parametrize("raw", [b"{not json", b"", b"[1,2]", b"\xff\xfe"])
def test_malformed_body_400(call, raw):
    assert call("POST", COL, raw=raw)[0] == 400


@pytest.mark.parametrize("body", [{}, {"status": "confirmed"}, {"status": "CANCELLED"}, {"status": 1}])
def test_patch_invalid_status_400(call, body):
    _, h, _ = create(call)
    st, _, b = call("PATCH", h["Location"], body)
    assert st == 400 and b["error"]["code"] == "invalid_request"
    validate_schema(ITEM_T, "patch", 400, b)


# --- відсутній ресурс: 404 ---
def test_unknown_booking_404(call):
    st, _, b = call("GET", f"{COL}/bk-9")
    assert st == 404 and b["error"]["code"] == "booking_not_found"
    validate_schema(ITEM_T, "get", 404, b)


def test_unknown_equipment_404(call):
    for m, p, body in (("GET", "/equipment/x/bookings", None), ("POST", "/equipment/x/bookings", BODY),
                       ("GET", "/equipment/x/bookings/bk-1", None), ("PATCH", "/equipment/x/bookings/bk-1", {"status": "cancelled"})):
        st, _, b = call(m, p, body)
        assert st == 404 and b["error"]["code"] == "equipment_not_found"


def test_unknown_route_404_and_405(call):
    assert call("GET", "/nope")[0] == 404
    assert call("DELETE", COL)[0] == 405 and call("PUT", f"{COL}/bk-1", {})[0] == 405


# --- конфлікти стану: 409 ---
def test_overlap_409(call):
    create(call)
    st, _, b = create(call, {"user_id": "u2", "start": "2026-12-01T10:30:00+00:00", "end": "2026-12-01T11:30:00+00:00"})
    assert st == 409 and b["error"]["code"] == "booking_overlap"
    validate_schema(COL_T, "post", 409, b)


def test_maintenance_409(call):
    st, _, b = call("POST", "/equipment/spectrometer-1/bookings", BODY)
    assert st == 409 and b["error"]["code"] == "equipment_unavailable"


@pytest.mark.parametrize("first,second", [("cancelled", "completed"), ("cancelled", "cancelled"),
                                          ("completed", "cancelled"), ("no_show", "completed")])
def test_forbidden_transition_409(call, first, second):
    _, h, _ = create(call)
    assert call("PATCH", h["Location"], {"status": first})[0] == 200
    st, _, b = call("PATCH", h["Location"], {"status": second})
    assert st == 409 and b["error"]["code"] == "invalid_state_transition"
    validate_schema(ITEM_T, "patch", 409, b)


# --- транспорт: ті самі відповіді через справжній HTTP-сервер ---
def test_real_http_roundtrip(server):
    def req(method, path, body=None):
        r = urllib.request.Request(server + path, method=method, data=json.dumps(body).encode() if body else None,
                                   headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(r) as x:
                return x.status, dict(x.headers), json.loads(x.read())
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers), json.loads(e.read())
    st, h, b = req("POST", COL, BODY)
    assert st == 201 and h["Location"] == f"{COL}/bk-1" and h["Content-Type"].startswith("application/json")
    assert req("POST", COL, BODY)[0] == 409
    assert req("GET", f"{COL}/bk-9")[0] == 404
    assert req("PATCH", f"{COL}/bk-1", {"status": "no_show"})[2]["status"] == "no_show"


# --- відокремлення транспорту від домену ---
def test_domain_does_not_import_api():
    import pathlib, re
    for f in (pathlib.Path(__file__).parent.parent / "src/labbook/domain").glob("*.py"):
        assert not re.search(r"labbook\.api|http\.server|urllib", f.read_text(), re.M), f


def test_events_are_collected_by_service(svc, call):
    create(call)
    assert [type(e).__name__ for e in svc.events] == ["BookingConfirmed"]


# --- сама специфікація ---
def test_spec_is_openapi_311_and_every_example_matches_schema():
    from jsonschema import Draft202012Validator
    assert SPEC["openapi"] == "3.1.1"
    n = 0
    for path, item in SPEC["paths"].items():
        for method, op in item.items():
            if method == "parameters":
                continue
            assert op.get("operationId") and op.get("summary") and op["responses"]
            for status, resp in op["responses"].items():
                media = resp.get("content", {}).get("application/json", {})
                if "example" in media:
                    validate_schema(path, method, status, media["example"]); n += 1
            rb = op.get("requestBody", {}).get("content", {}).get("application/json")
            if rb:
                sch = {**rb["schema"], "components": SPEC["components"]}
                assert not list(Draft202012Validator(sch).iter_errors(rb["example"]))
    assert n >= 6


def test_spec_documents_required_statuses():
    ops = SPEC["paths"][COL_T]["post"]["responses"], SPEC["paths"][ITEM_T]["patch"]["responses"]
    assert {"201", "400", "404", "409"} <= set(ops[0]) and {"200", "400", "404", "409"} <= set(ops[1])
