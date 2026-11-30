from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from .contracts import ReserveSlot, ReleaseSlot, ChargeQuota, Reply


class SagaStatus(Enum):
    STARTED = "STARTED"
    SLOT_RESERVED = "SLOT_RESERVED"
    COMPLETED = "COMPLETED"
    COMPENSATING = "COMPENSATING"
    COMPENSATED = "COMPENSATED"
    COMPENSATION_PENDING = "COMPENSATION_PENDING"   # явний стан очікування повтору компенсації
    FAILED = "FAILED"                               # крок 1 не виконано, компенсувати нічого


@dataclass(frozen=True)
class BookSlotRequest:
    saga_id: str
    booking_id: str
    equipment_id: str
    user_id: str
    start: datetime
    end: datetime
    hours: float


@dataclass
class SagaRecord:
    request: BookSlotRequest
    status: SagaStatus = SagaStatus.STARTED
    reason: str | None = None


class BookingOrchestrator:
    """Оркестратор Saga: керує послідовністю, не володіє даними учасників."""

    def __init__(self, booking, quota):
        self.booking, self.quota = booking, quota
        self.sagas: dict[str, SagaRecord] = {}
        self.log: list[str] = []          # діагностичний журнал (не Event Sourcing)

    def _log(self, saga_id, text):
        self.log.append(f"{len(self.log) + 1:02d} [{saga_id}] {text}")

    def _send(self, saga_id, cmd) -> Reply:
        self._log(saga_id, f"-> {type(cmd).__name__} op={cmd.operation_id}")
        r = self.booking.handle(cmd) if isinstance(cmd, (ReserveSlot, ReleaseSlot)) else self.quota.handle(cmd)
        tag = "ok" if r.ok else f"ERR {r.error}"
        self._log(saga_id, f"<- {type(cmd).__name__} {tag}{' (duplicate)' if r.duplicate else ''}")
        return r

    def start(self, req: BookSlotRequest) -> SagaStatus:
        if req.saga_id in self.sagas:     # повторна команда старту: ефекту немає
            st = self.sagas[req.saga_id].status
            self._log(req.saga_id, f"повторний старт ігноровано, стан {st.value}")
            return st
        rec = self.sagas[req.saga_id] = SagaRecord(req)
        self._log(req.saga_id, "saga STARTED")
        r1 = self._send(req.saga_id, ReserveSlot(req.saga_id, f"{req.saga_id}:reserve", req.booking_id,
                                                 req.equipment_id, req.user_id, req.start, req.end))
        if not r1.ok:
            rec.status, rec.reason = SagaStatus.FAILED, r1.error
            self._log(req.saga_id, f"крок 1 відхилено: {r1.error}; стан FAILED")
            return rec.status
        rec.status = SagaStatus.SLOT_RESERVED
        r2 = self._send(req.saga_id, ChargeQuota(req.saga_id, f"{req.saga_id}:charge", req.user_id, req.hours))
        if r2.ok:
            rec.status = SagaStatus.COMPLETED
            self._log(req.saga_id, "saga COMPLETED")
            return rec.status
        rec.reason = r2.error
        self._log(req.saga_id, f"крок 2 відхилено: {r2.error}; запуск компенсації")
        return self._compensate(rec)

    def retry_compensation(self, saga_id: str) -> SagaStatus:
        rec = self.sagas[saga_id]
        if rec.status is not SagaStatus.COMPENSATION_PENDING:
            self._log(saga_id, f"повтор компенсації не потрібен, стан {rec.status.value}")
            return rec.status
        self._log(saga_id, "повтор компенсації")
        return self._compensate(rec)

    def _compensate(self, rec: SagaRecord) -> SagaStatus:
        req = rec.request
        rec.status = SagaStatus.COMPENSATING
        r = self._send(req.saga_id, ReleaseSlot(req.saga_id, f"{req.saga_id}:release",
                                                req.booking_id, req.equipment_id))
        if r.ok:
            rec.status = SagaStatus.COMPENSATED
            self._log(req.saga_id, "saga COMPENSATED")
        else:
            rec.status = SagaStatus.COMPENSATION_PENDING
            self._log(req.saga_id, f"компенсація не вдалася ({r.error}); стан COMPENSATION_PENDING, потрібен повтор")
        return rec.status
