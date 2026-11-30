from typing import Protocol, Optional
from .schedule import EquipmentSchedule
from .values import EquipmentId


class ScheduleRepository(Protocol):
    """Порт: що домену потрібно від сховища. Реалізації живуть в адаптерах."""
    def get(self, equipment_id: EquipmentId) -> Optional[EquipmentSchedule]: ...
    def save(self, schedule: EquipmentSchedule) -> None: ...
