from dataclasses import replace
from datetime import datetime
from ..domain import (BookingId, EquipmentId, UserId, TimeSlot, EquipmentSchedule,
                      BookingStatus, DomainError, BookingNotFound)
from ..adapters.memory import InMemoryScheduleRepository
from .contracts import Command, Reply, ReserveSlot, ReleaseSlot, ChargeQuota


class _Idempotent:
    """Спільна логіка: результат команди кешується за (тип, operation_id)."""

    def __init__(self):
        self._done: dict[tuple[str, str], Reply] = {}

    def handle(self, cmd: Command) -> Reply:
        key = (type(cmd).__name__, cmd.operation_id)
        if key in self._done:
            return replace(self._done[key], duplicate=True)   # повтор: без нового ефекту
        reply = self._execute(cmd)
        if reply.ok or reply.error != "Unavailable":          # тимчасову відмову не кешуємо
            self._done[key] = reply
        return reply

    def _execute(self, cmd: Command) -> Reply:  # pragma: no cover
        raise NotImplementedError


class BookingParticipant(_Idempotent):
    """Власник стану розкладів. Використовує агрегат EquipmentSchedule з ЛР2."""

    def __init__(self, repo: InMemoryScheduleRepository, now: datetime):
        super().__init__()
        self.repo, self.now = repo, now
        self.release_failures = 0      # скільки разів компенсація має впасти (імітація відмови)

    def _execute(self, cmd: Command) -> Reply:
        if isinstance(cmd, ReserveSlot):
            return self._reserve(cmd)
        if isinstance(cmd, ReleaseSlot):
            return self._release(cmd)
        return Reply(cmd.saga_id, cmd.operation_id, False, "UnknownCommand")

    def _reserve(self, c: ReserveSlot) -> Reply:
        eq = EquipmentId(c.equipment_id)
        sched = self.repo.get(eq) or EquipmentSchedule(eq)
        try:
            sched.book(BookingId(c.booking_id), UserId(c.user_id), TimeSlot(c.start, c.end), self.now)
        except DomainError as e:
            return Reply(c.saga_id, c.operation_id, False, type(e).__name__)
        self.repo.save(sched)
        return Reply(c.saga_id, c.operation_id, True)

    def _release(self, c: ReleaseSlot) -> Reply:
        if self.release_failures > 0:
            self.release_failures -= 1
            return Reply(c.saga_id, c.operation_id, False, "Unavailable")
        sched = self.repo.get(EquipmentId(c.equipment_id))
        try:
            b = sched.get(BookingId(c.booking_id)) if sched else None
        except BookingNotFound:
            b = None
        if b is None or b.status is BookingStatus.CANCELLED:
            return Reply(c.saga_id, c.operation_id, True)     # нічого компенсувати
        sched.cancel(BookingId(c.booking_id), self.now)
        self.repo.save(sched)
        return Reply(c.saga_id, c.operation_id, True)

    # читання стану для перевірок
    def snapshot(self, equipment_id: str) -> list[tuple[str, str]]:
        s = self.repo.get(EquipmentId(equipment_id))
        return [(b.id.value, b.status.value) for b in s.bookings] if s else []


class QuotaParticipant(_Idempotent):
    """Власник стану квот: залишок годин користувача."""

    def __init__(self, balances: dict[str, float]):
        super().__init__()
        self.balances = dict(balances)
        self.unavailable = False        # імітація відмови сервісу

    def _execute(self, cmd: Command) -> Reply:
        if not isinstance(cmd, ChargeQuota):
            return Reply(cmd.saga_id, cmd.operation_id, False, "UnknownCommand")
        if self.unavailable:
            return Reply(cmd.saga_id, cmd.operation_id, False, "Unavailable")
        if self.balances.get(cmd.user_id, 0) < cmd.hours:
            return Reply(cmd.saga_id, cmd.operation_id, False, "QuotaExceeded")
        self.balances[cmd.user_id] -= cmd.hours
        return Reply(cmd.saga_id, cmd.operation_id, True)
