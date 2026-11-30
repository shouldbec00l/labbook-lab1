import copy
from typing import Optional
from ..domain.schedule import EquipmentSchedule
from ..domain.values import EquipmentId


class InMemoryScheduleRepository:
    """Адаптер порту ScheduleRepository: зберігає глибокі копії агрегатів у словнику."""

    def __init__(self):
        self._data: dict[EquipmentId, EquipmentSchedule] = {}

    def get(self, equipment_id: EquipmentId) -> Optional[EquipmentSchedule]:
        s = self._data.get(equipment_id)
        return copy.deepcopy(s) if s is not None else None

    def save(self, schedule: EquipmentSchedule) -> None:
        self._data[schedule.equipment_id] = copy.deepcopy(schedule)
