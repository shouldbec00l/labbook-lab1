"""Автоматичне виявлення несумісних змін контракту (серіалізатор провайдера підміняється тимчасово)."""
import pathlib
import pytest
from labbook.api import http
from labbook.contracts.verify import verify_all
from conftest import validate_schema

PATH = pathlib.Path(__file__).parent.parent.parent / "contracts/booking-client.expectations.json"
original = http.booking_to_json


def failures():
    return {k: v for k, v in verify_all(PATH).items() if v}


def patch(monkeypatch, fn):
    monkeypatch.setattr(http, "booking_to_json", lambda eid, b: fn(original(eid, b)))


def test_baseline_is_compatible():
    assert failures() == {}


def test_removed_field_is_detected(monkeypatch):
    patch(monkeypatch, lambda d: {k: v for k, v in d.items() if k != "status"})
    f = failures()
    assert f and any("body.status: поле відсутнє" in p for ps in f.values() for p in ps)


def test_renamed_field_is_detected(monkeypatch):
    patch(monkeypatch, lambda d: {("state" if k == "status" else k): v for k, v in d.items()})
    assert failures()


def test_changed_type_is_detected(monkeypatch):
    patch(monkeypatch, lambda d: {**d, "id": 1})
    f = failures()
    assert f and any("очікувано тип string" in p for ps in f.values() for p in ps)


def test_added_optional_field_is_compatible(monkeypatch):
    patch(monkeypatch, lambda d: {**d, "notes": None, "created_at": "2026-12-01T08:00:00+00:00"})
    assert failures() == {}


def test_changed_value_casing_is_detected(monkeypatch):
    patch(monkeypatch, lambda d: {**d, "status": d["status"].upper()})
    assert failures()


def test_semantic_change_passes_schema_but_fails_contract(monkeypatch, call):
    """Змінено зміст: скасоване бронювання повертається як «no_show». Значення є в enum схеми,
    тож схема лишається валідною, а очікування споживача порушено."""
    patch(monkeypatch, lambda d: {**d, "status": "no_show" if d["status"] == "cancelled" else d["status"]})
    _, h, _ = call("POST", "/equipment/microscope-1/bookings",
                   {"user_id": "u1", "start": "2026-12-01T10:00:00+00:00", "end": "2026-12-01T11:00:00+00:00"})
    st, _, body = call("PATCH", h["Location"], {"status": "cancelled"})
    validate_schema("/equipment/{equipment_id}/bookings/{booking_id}", "patch", st, body)   # схема не помічає
    f = failures()
    assert "скасування бронювання" in f and any("'cancelled'" in p for p in f["скасування бронювання"])


def test_changed_error_code_is_detected(monkeypatch):
    real = http._error
    monkeypatch.setattr(http, "_error", lambda s, c, m: real(s, "conflict" if c == "booking_overlap" else c, m))
    assert "конфлікт слота" in failures()
