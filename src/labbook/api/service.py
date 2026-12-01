"""Прикладний шар: сценарії використання поверх доменного ядра (ЛР2). Не знає про HTTP."""
import threading
from datetime import datetime
from ..domain import (EquipmentSchedule, EquipmentId, BookingId, UserId, TimeSlot, Booking)


class EquipmentNotFound(Exception):
    pass


class BookingService:
    def __init__(self, repo, clock, new_id):
        self.repo, self.clock, self.new_id = repo, clock, new_id
        self.events: list = []            # опубліковані події (доставка поза межами ЛР5)
        self._lock = threading.Lock()     # одна зміна агрегату за раз у цьому процесі

    def register_equipment(self, equipment_id: str, under_maintenance: bool = False) -> None:
        if self.repo.get(EquipmentId(equipment_id)) is None:
            self.repo.save(EquipmentSchedule(EquipmentId(equipment_id), under_maintenance))

    def _schedule(self, equipment_id: str) -> EquipmentSchedule:
        s = self.repo.get(EquipmentId(equipment_id))
        if s is None:
            raise EquipmentNotFound(equipment_id)
        return s

    def create(self, equipment_id: str, user_id: str, start: datetime, end: datetime) -> Booking:
        with self._lock:
            s = self._schedule(equipment_id)
            b = s.book(BookingId(self.new_id()), UserId(user_id), TimeSlot(start, end), self.clock())
            self.repo.save(s)
            self.events.extend(s.pull_events())
            return b

    def get(self, equipment_id: str, booking_id: str) -> Booking:
        return self._schedule(equipment_id).get(BookingId(booking_id))

    def list(self, equipment_id: str) -> list[Booking]:
        return list(self._schedule(equipment_id).bookings)

    def change_status(self, equipment_id: str, booking_id: str, status: str) -> Booking:
        with self._lock:
            s = self._schedule(equipment_id)
            bid, now = BookingId(booking_id), self.clock()
            if status == "cancelled":
                s.cancel(bid, now)
            elif status == "completed":
                s.complete(bid, now)
            elif status == "no_show":
                s.mark_no_show(bid)
            else:
                raise ValueError(status)
            self.repo.save(s)
            self.events.extend(s.pull_events())
            return s.get(bid)
