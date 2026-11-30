class DomainError(Exception):
    """Базова помилка порушення правил домену."""

class InvalidTimeSlot(DomainError):
    """Недопустиме значення інтервалу (об'єкт-значення)."""

class BookingOverlap(DomainError):
    """Інваріант I1: активні бронювання одного обладнання не перетинаються."""

class EquipmentUnavailable(DomainError):
    """Інваріант I2: обладнання на обслуговуванні не бронюється."""

class InvalidStateTransition(DomainError):
    """Заборонений перехід стану бронювання."""

class BookingNotFound(DomainError):
    pass
