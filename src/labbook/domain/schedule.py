from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from .errors import (BookingOverlap, EquipmentUnavailable, InvalidStateTransition,
                     BookingNotFound, InvalidTimeSlot)
from .events import DomainEvent, BookingConfirmed, BookingCancelled, BookingCompleted
from .values import BookingId, EquipmentId, UserId, TimeSlot


class BookingStatus(Enum):
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"
    COMPLETED = "completed"
    NO_SHOW = "no_show"


# Дозволені переходи стану бронювання (стан CONFIRMED є початковим).
ALLOWED = {
    BookingStatus.CONFIRMED: {BookingStatus.CANCELLED, BookingStatus.COMPLETED, BookingStatus.NO_SHOW},
    BookingStatus.CANCELLED: set(),
    BookingStatus.COMPLETED: set(),
    BookingStatus.NO_SHOW: set(),
}


@dataclass
class Booking:
    """Сутність усередині агрегату; змінюється лише через корінь EquipmentSchedule."""
    id: BookingId
    user_id: UserId
    slot: TimeSlot
    status: BookingStatus = BookingStatus.CONFIRMED

    def _move(self, new: BookingStatus) -> None:
        if new not in ALLOWED[self.status]:
            raise InvalidStateTransition(f"{self.status.value} -> {new.value} заборонено")
        self.status = new

    @property
    def active(self) -> bool:
        return self.status is BookingStatus.CONFIRMED


class EquipmentSchedule:
    """Корінь агрегату: розклад одного обладнання. Межа узгодженості для слотів.

    Інваріанти:
      I1. Активні бронювання не перетинаються в часі.
      I2. На обладнання, що перебуває на обслуговуванні, бронювання не створюються.
      I3. Бронювання не можна створити в минулому.
      I4. Стан бронювання змінюється лише за дозволеними переходами.
    """

    def __init__(self, equipment_id: EquipmentId, under_maintenance: bool = False):
        self.equipment_id = equipment_id
        self.under_maintenance = under_maintenance
        self._bookings: dict[BookingId, Booking] = {}
        self._events: list[DomainEvent] = []

    # --- читання ---
    @property
    def bookings(self) -> tuple[Booking, ...]:
        return tuple(self._bookings.values())

    def get(self, booking_id: BookingId) -> Booking:
        try:
            return self._bookings[booking_id]
        except KeyError:
            raise BookingNotFound(booking_id.value) from None

    def pull_events(self) -> list[DomainEvent]:
        ev, self._events = self._events, []
        return ev

    # --- команди ---
    def book(self, booking_id: BookingId, user_id: UserId, slot: TimeSlot, now: datetime) -> Booking:
        if self.under_maintenance:
            raise EquipmentUnavailable("обладнання на обслуговуванні")
        if slot.start < now:
            raise InvalidTimeSlot("не можна бронювати в минулому")
        if any(b.active and b.slot.overlaps(slot) for b in self._bookings.values()):
            raise BookingOverlap("слот перетинається з наявним бронюванням")
        b = Booking(booking_id, user_id, slot)
        self._bookings[booking_id] = b
        self._events.append(BookingConfirmed(now, booking_id, self.equipment_id, user_id, slot))
        return b

    def cancel(self, booking_id: BookingId, now: datetime) -> None:
        b = self.get(booking_id)
        b._move(BookingStatus.CANCELLED)
        self._events.append(BookingCancelled(now, b.id, self.equipment_id, b.slot))

    def complete(self, booking_id: BookingId, now: datetime) -> None:
        b = self.get(booking_id)
        b._move(BookingStatus.COMPLETED)
        self._events.append(BookingCompleted(now, b.id, self.equipment_id))

    def mark_no_show(self, booking_id: BookingId) -> None:
        self.get(booking_id)._move(BookingStatus.NO_SHOW)
