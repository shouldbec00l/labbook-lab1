from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime, timedelta
from .errors import InvalidTimeSlot

MIN_DURATION = timedelta(minutes=15)
MAX_DURATION = timedelta(hours=8)


@dataclass(frozen=True)
class BookingId:
    value: str


@dataclass(frozen=True)
class EquipmentId:
    value: str


@dataclass(frozen=True)
class UserId:
    value: str


@dataclass(frozen=True)
class TimeSlot:
    """Об'єкт-значення: інтервал бронювання [start, end). Незмінний, порівнюється за значенням."""
    start: datetime
    end: datetime

    def __post_init__(self):
        if self.start.tzinfo is None or self.end.tzinfo is None:
            raise InvalidTimeSlot("час має бути із часовою зоною")
        if self.end <= self.start:
            raise InvalidTimeSlot("завершення має бути пізніше за початок")
        d = self.end - self.start
        if d < MIN_DURATION or d > MAX_DURATION:
            raise InvalidTimeSlot("тривалість має бути від 15 хвилин до 8 годин")

    def overlaps(self, other: "TimeSlot") -> bool:
        return self.start < other.end and other.start < self.end

    @property
    def duration(self) -> timedelta:
        return self.end - self.start
