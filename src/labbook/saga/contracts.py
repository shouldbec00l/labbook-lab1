"""Контракти команд і відповідей Saga «резерв слота -> списання годин квоти».

Команда ідентифікується типом та operation_id; пов'язані кроки одного процесу мають спільний saga_id.
"""
from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass(frozen=True)
class Command:
    saga_id: str
    operation_id: str


@dataclass(frozen=True)
class ReserveSlot(Command):          # крок 1 (власник даних: Booking)
    booking_id: str
    equipment_id: str
    user_id: str
    start: datetime
    end: datetime


@dataclass(frozen=True)
class ReleaseSlot(Command):          # компенсація кроку 1
    booking_id: str
    equipment_id: str


@dataclass(frozen=True)
class ChargeQuota(Command):          # крок 2 (власник даних: Quota)
    user_id: str
    hours: float


@dataclass(frozen=True)
class Reply:
    saga_id: str
    operation_id: str
    ok: bool
    error: Optional[str] = None      # QuotaExceeded, BookingOverlap, Unavailable, ...
    duplicate: bool = False          # True, якщо це повтор уже виконаної команди (ефекту немає)
