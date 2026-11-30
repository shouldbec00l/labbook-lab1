import pytest
from labbook.saga.world import build, request, state, EQ
from labbook.saga.orchestrator import SagaStatus
from labbook.saga.contracts import ReserveSlot, ReleaseSlot, ChargeQuota


# 1. Успішний процес
def test_saga_success():
    o, b, q = build()
    assert o.start(request()) is SagaStatus.COMPLETED
    s = state(o, b, q)
    assert s["bookings"] == [("b1", "confirmed")] and s["quota_u1"] == 3.0
    assert any("COMPLETED" in l for l in o.log)


# 2. Відмова другого кроку з компенсацією
def test_step2_failure_compensates():
    o, b, q = build(balance=1.0)
    assert o.start(request()) is SagaStatus.COMPENSATED
    s = state(o, b, q)
    assert s["bookings"] == [("b1", "cancelled")] and s["quota_u1"] == 1.0
    assert any("QuotaExceeded" in l for l in o.log) and any("ReleaseSlot ok" in l for l in o.log)


def test_step2_unavailable_also_compensates():
    o, b, q = build(); q.unavailable = True
    assert o.start(request()) is SagaStatus.COMPENSATED
    assert state(o, b, q)["bookings"] == [("b1", "cancelled")]


def test_slot_can_be_rebooked_after_compensation():
    o, b, q = build(balance=1.0)
    o.start(request("s1", "b1"))
    q.balances["u1"] = 5.0
    assert o.start(request("s2", "b2")) is SagaStatus.COMPLETED


def test_step1_failure_needs_no_compensation():
    o, b, q = build()
    o.start(request("s1", "b1"))
    assert o.start(request("s2", "b2")) is SagaStatus.FAILED      # слот зайнятий
    assert q.balances["u1"] == 3.0                                 # другу квоту не списано
    assert not any("ReleaseSlot" in l and "[s2]" in l for l in o.log)


# 3. Повтор команд без повторного ефекту
def test_duplicate_saga_start_has_no_effect():
    o, b, q = build(); r = request()
    o.start(r); o.start(r)
    assert len(b.snapshot(EQ)) == 1 and q.balances["u1"] == 3.0
    assert any("повторний старт ігноровано" in l for l in o.log)


def test_duplicate_participant_commands_have_no_effect():
    o, b, q = build(); r = request(); o.start(r)
    r1 = b.handle(ReserveSlot("s1", "s1:reserve", "b1", EQ, "u1", r.start, r.end))
    r2 = q.handle(ChargeQuota("s1", "s1:charge", "u1", 2.0))
    assert r1.ok and r1.duplicate and r2.ok and r2.duplicate
    assert len(b.snapshot(EQ)) == 1 and q.balances["u1"] == 3.0


def test_duplicate_compensation_has_no_effect():
    o, b, q = build(balance=1.0); o.start(request())
    r = b.handle(ReleaseSlot("s1", "s1:release", "b1", EQ))
    assert r.ok and r.duplicate and b.snapshot(EQ) == [("b1", "cancelled")]


def test_different_operation_id_is_new_command():
    o, b, q = build(); o.start(request())
    r = q.handle(ChargeQuota("s1", "other-op", "u1", 2.0))
    assert not r.duplicate and q.balances["u1"] == 1.0


# 4. Помилка компенсації з подальшим повтором
def test_compensation_failure_then_retry():
    o, b, q = build(balance=1.0); b.release_failures = 1
    assert o.start(request()) is SagaStatus.COMPENSATION_PENDING
    assert state(o, b, q)["bookings"] == [("b1", "confirmed")]    # слот ще утримується
    assert o.retry_compensation("s1") is SagaStatus.COMPENSATED
    assert state(o, b, q)["bookings"] == [("b1", "cancelled")]
    assert any("COMPENSATION_PENDING" in l for l in o.log)


def test_compensation_may_fail_several_times():
    o, b, q = build(balance=1.0); b.release_failures = 2
    o.start(request())
    assert o.retry_compensation("s1") is SagaStatus.COMPENSATION_PENDING
    assert o.retry_compensation("s1") is SagaStatus.COMPENSATED


def test_retry_when_not_pending_is_noop():
    o, b, q = build(); o.start(request())
    assert o.retry_compensation("s1") is SagaStatus.COMPLETED
    assert q.balances["u1"] == 3.0


# власність даних
def test_orchestrator_does_not_own_participant_state():
    o, b, q = build()
    assert not hasattr(o, "balances") and not hasattr(o, "repo")
