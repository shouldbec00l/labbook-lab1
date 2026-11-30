from datetime import datetime, timedelta, timezone
import pytest
from labbook.domain import *
from labbook.adapters.memory import InMemoryScheduleRepository

NOW = datetime(2026, 12, 1, 8, 0, tzinfo=timezone.utc)
EQ = EquipmentId("microscope-1")
U1, U2 = UserId("u1"), UserId("u2")


def slot(h, m=0, minutes=60):
    s = datetime(2026, 12, 1, h, m, tzinfo=timezone.utc)
    return TimeSlot(s, s + timedelta(minutes=minutes))


def new():
    return EquipmentSchedule(EQ)


# --- створення та об'єкт-значення ---
def test_create_valid_booking():
    s = new()
    b = s.book(BookingId("b1"), U1, slot(10), NOW)
    assert b.status is BookingStatus.CONFIRMED and len(s.bookings) == 1


def test_timeslot_value_equality():
    assert slot(10) == slot(10) and hash(slot(10)) == hash(slot(10))


@pytest.mark.parametrize("start,end", [
    (datetime(2026, 12, 1, 10, tzinfo=timezone.utc), datetime(2026, 12, 1, 10, tzinfo=timezone.utc)),
    (datetime(2026, 12, 1, 11, tzinfo=timezone.utc), datetime(2026, 12, 1, 10, tzinfo=timezone.utc)),
    (datetime(2026, 12, 1, 10, tzinfo=timezone.utc), datetime(2026, 12, 1, 10, 5, tzinfo=timezone.utc)),
    (datetime(2026, 12, 1, 0, tzinfo=timezone.utc), datetime(2026, 12, 1, 12, tzinfo=timezone.utc)),
])
def test_invalid_timeslot_rejected(start, end):
    with pytest.raises(InvalidTimeSlot):
        TimeSlot(start, end)


def test_naive_datetime_rejected():
    with pytest.raises(InvalidTimeSlot):
        TimeSlot(datetime(2026, 12, 1, 10), datetime(2026, 12, 1, 11))


# --- інваріанти ---
def test_overlap_violates_I1():
    s = new(); s.book(BookingId("b1"), U1, slot(10), NOW)
    with pytest.raises(BookingOverlap):
        s.book(BookingId("b2"), U2, slot(10, 30), NOW)


def test_adjacent_slots_allowed():
    s = new(); s.book(BookingId("b1"), U1, slot(10), NOW)
    s.book(BookingId("b2"), U2, slot(11), NOW)
    assert len(s.bookings) == 2


def test_cancelled_slot_can_be_rebooked():
    s = new(); s.book(BookingId("b1"), U1, slot(10), NOW)
    s.cancel(BookingId("b1"), NOW)
    s.book(BookingId("b2"), U2, slot(10), NOW)


def test_maintenance_violates_I2():
    s = EquipmentSchedule(EQ, under_maintenance=True)
    with pytest.raises(EquipmentUnavailable):
        s.book(BookingId("b1"), U1, slot(10), NOW)


def test_past_booking_violates_I3():
    s = new()
    with pytest.raises(InvalidTimeSlot):
        s.book(BookingId("b1"), U1, slot(7), NOW)


# --- переходи стану ---
@pytest.mark.parametrize("op", ["cancel", "complete"])
def test_forbidden_transition_from_final_state(op):
    s = new(); s.book(BookingId("b1"), U1, slot(10), NOW)
    s.cancel(BookingId("b1"), NOW)
    with pytest.raises(InvalidStateTransition):
        getattr(s, op)(BookingId("b1"), NOW)


def test_completed_cannot_be_cancelled():
    s = new(); s.book(BookingId("b1"), U1, slot(10), NOW)
    s.complete(BookingId("b1"), NOW)
    with pytest.raises(InvalidStateTransition):
        s.cancel(BookingId("b1"), NOW)


def test_no_show_then_complete_forbidden():
    s = new(); s.book(BookingId("b1"), U1, slot(10), NOW)
    s.mark_no_show(BookingId("b1"))
    with pytest.raises(InvalidStateTransition):
        s.complete(BookingId("b1"), NOW)


def test_unknown_booking():
    with pytest.raises(BookingNotFound):
        new().cancel(BookingId("x"), NOW)


# --- події ---
def test_event_after_successful_booking():
    s = new(); s.book(BookingId("b1"), U1, slot(10), NOW)
    ev = s.pull_events()
    assert len(ev) == 1 and isinstance(ev[0], BookingConfirmed)
    assert ev[0].booking_id == BookingId("b1") and ev[0].occurred_at == NOW
    assert s.pull_events() == []


def test_no_event_on_failed_operation():
    s = new(); s.book(BookingId("b1"), U1, slot(10), NOW); s.pull_events()
    with pytest.raises(BookingOverlap):
        s.book(BookingId("b2"), U2, slot(10), NOW)
    assert s.pull_events() == []


def test_events_on_cancel_and_complete():
    s = new()
    s.book(BookingId("b1"), U1, slot(10), NOW); s.book(BookingId("b2"), U2, slot(12), NOW)
    s.pull_events()
    s.cancel(BookingId("b1"), NOW); s.complete(BookingId("b2"), NOW)
    assert [type(e) for e in s.pull_events()] == [BookingCancelled, BookingCompleted]


# --- порт і адаптер ---
def test_repository_save_and_get():
    repo = InMemoryScheduleRepository()
    s = new(); s.book(BookingId("b1"), U1, slot(10), NOW)
    repo.save(s)
    got = repo.get(EQ)
    assert got is not None and got.get(BookingId("b1")).slot == slot(10)


def test_repository_missing_returns_none():
    assert InMemoryScheduleRepository().get(EquipmentId("none")) is None


def test_repository_isolates_aggregate_state():
    repo = InMemoryScheduleRepository()
    s = new(); s.book(BookingId("b1"), U1, slot(10), NOW); repo.save(s)
    s.cancel(BookingId("b1"), NOW)          # зміна без save не потрапляє в сховище
    assert repo.get(EQ).get(BookingId("b1")).status is BookingStatus.CONFIRMED


def test_invariant_holds_after_reload():
    repo = InMemoryScheduleRepository()
    s = new(); s.book(BookingId("b1"), U1, slot(10), NOW); repo.save(s)
    again = repo.get(EQ)
    with pytest.raises(BookingOverlap):
        again.book(BookingId("b2"), U2, slot(10), NOW)


def test_domain_does_not_import_infrastructure():
    import pathlib, re
    for f in pathlib.Path(__file__).parent.parent.joinpath("src/labbook/domain").glob("*.py"):
        assert not re.search(r"^\s*(import|from)\s+(labbook\.adapters|sqlalchemy|fastapi|psycopg)", f.read_text(), re.M), f
