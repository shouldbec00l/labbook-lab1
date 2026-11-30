"""Доменне ядро контексту «Бронювання» (без залежностей від БД та UI)."""
from .errors import (DomainError, InvalidTimeSlot, BookingOverlap, EquipmentUnavailable,
                     InvalidStateTransition, BookingNotFound)
from .values import TimeSlot, BookingId, EquipmentId, UserId
from .events import DomainEvent, BookingConfirmed, BookingCancelled, BookingCompleted
from .schedule import Booking, BookingStatus, EquipmentSchedule
from .ports import ScheduleRepository
