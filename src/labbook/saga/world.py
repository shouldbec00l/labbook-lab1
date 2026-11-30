from datetime import datetime, timedelta, timezone
from ..adapters.memory import InMemoryScheduleRepository
from .participants import BookingParticipant, QuotaParticipant
from .orchestrator import BookingOrchestrator, BookSlotRequest

NOW = datetime(2026, 12, 1, 8, 0, tzinfo=timezone.utc)
EQ = "microscope-1"


def build(balance: float = 5.0):
    booking = BookingParticipant(InMemoryScheduleRepository(), NOW)
    quota = QuotaParticipant({"u1": balance})
    return BookingOrchestrator(booking, quota), booking, quota


def request(saga_id="s1", booking_id="b1", hours=2.0):
    start = datetime(2026, 12, 1, 10, tzinfo=timezone.utc)
    return BookSlotRequest(saga_id, booking_id, EQ, "u1", start, start + timedelta(hours=hours), hours)


def state(orch, booking, quota, saga_id="s1"):
    s = orch.sagas.get(saga_id)
    return {"saga": s.status.value if s else None, "bookings": booking.snapshot(EQ),
            "quota_u1": quota.balances["u1"]}
