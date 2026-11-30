from dataclasses import dataclass
from datetime import datetime
from .values import BookingId, EquipmentId, UserId, TimeSlot


@dataclass(frozen=True)
class DomainEvent:
    occurred_at: datetime


@dataclass(frozen=True)
class BookingConfirmed(DomainEvent):
    booking_id: BookingId
    equipment_id: EquipmentId
    user_id: UserId
    slot: TimeSlot


@dataclass(frozen=True)
class BookingCancelled(DomainEvent):
    booking_id: BookingId
    equipment_id: EquipmentId
    slot: TimeSlot


@dataclass(frozen=True)
class BookingCompleted(DomainEvent):
    booking_id: BookingId
    equipment_id: EquipmentId
