# 7. Лабораторна робота №2: DDD і доменне ядро

## 7.1 Піддомени

| Піддомен | Тип | Обґрунтування |
|---|---|---|
| Бронювання та розклад обладнання | **Core** (ключовий) | Саме тут цінність системи: відсутність конфліктів, черга, правила слотів (QS2) |
| Каталог обладнання та допуски | Supporting | Потрібен для роботи ядра, але не відрізняє продукт; правила прості |
| Звіти про використання | Supporting | Читає дані ядра, власних складних правил немає |
| Сповіщення | Generic | Типова задача; може бути замінена готовим сервісом |
| Автентифікація | Generic | Делегована університетському SSO |

## 7.2 Обмежені контексти

1. **Бронювання (Booking)** — розклад, бронювання, скасування, завершення, черга. Реалізовано в цій роботі.
2. **Обладнання та допуски (Equipment & Access)** — каталог, статус «на обслуговуванні», допуски користувачів за інструктажем.
3. **Сповіщення (Notifications)** — підписки на події, шаблони, канали доставки.

Звіти зараз є читальною моделлю контексту «Бронювання» і не виділяються в окремий контекст (рішення переглядається разом з ADR-0001).

## 7.3 Карта контекстів

![Карта контекстів](diagrams/context-map.svg)

Вихідний файл: `diagrams/context-map.mmd`.

| Зв'язок | Патерн | Пояснення |
|---|---|---|
| Equipment & Access → Booking | Customer/Supplier, з шаром ACL у Booking | Booking отримує статус обладнання та допуск і перетворює їх у власні поняття (`under_maintenance`), не залежачи від моделі каталогу |
| Booking → Notifications | Published Language (події `BookingConfirmed`, `BookingCancelled`, `BookingCompleted`) | Booking публікує події, Notifications підписується; зворотної залежності немає |
| SSO → усі контексти | Open Host / Conformist | Використовується лише ідентифікатор користувача (`UserId`) |

Дві моделі одного поняття: «Обладнання» в Equipment & Access — картка з характеристиками, а в Booking — лише `EquipmentId` та розклад.

## 7.4 Словник (Ubiquitous Language)

| Термін | Визначення |
|---|---|
| Бронювання (Booking) | Підтверджене право користувача на обладнання в заданому інтервалі |
| Розклад обладнання (EquipmentSchedule) | Агрегат: усі бронювання одного обладнання; межа узгодженості |
| Слот (TimeSlot) | Об'єкт-значення: напіввідкритий інтервал [початок, кінець) 15 хв – 8 год із часовою зоною |
| Активне бронювання | Бронювання у стані `CONFIRMED`; лише воно займає час |
| Скасування | Перехід `CONFIRMED → CANCELLED`, звільняє слот |
| Завершення | Перехід `CONFIRMED → COMPLETED` після використання обладнання |
| Неявка (No-show) | Перехід `CONFIRMED → NO_SHOW`, користувач не прийшов |
| Обслуговування | Стан обладнання, коли бронювання недоступні |
| Допуск | Дозвіл користувача працювати з обладнанням (контекст Equipment & Access) |
| Подія домену | Факт, що відбувся: `BookingConfirmed`, `BookingCancelled`, `BookingCompleted` |
| Порт | Інтерфейс, потрібний домену (`ScheduleRepository`) |
| Адаптер | Реалізація порту (`InMemoryScheduleRepository`) |

## 7.5 Модель

**Агрегат `EquipmentSchedule`** (корінь) містить сутності `Booking`. Зовні змінюється лише через корінь. Один агрегат на одне обладнання: це та сама межа, у межах якої QS2 (0 подвійних бронювань) гарантується однією транзакцією.

**Об'єкти-значення:** `TimeSlot`, `BookingId`, `EquipmentId`, `UserId`.

**Події:** `BookingConfirmed`, `BookingCancelled`, `BookingCompleted` (збираються в корені, віддаються через `pull_events()` після успішної операції).

### Інваріанти

| № | Інваріант | Де захищається | Помилка |
|---|---|---|---|
| I0 | Кінець пізніше за початок; тривалість 15 хв – 8 год; час із зоною | `TimeSlot` | `InvalidTimeSlot` |
| I1 | Активні бронювання не перетинаються | `EquipmentSchedule.book` | `BookingOverlap` |
| I2 | На обладнання на обслуговуванні не бронюють | `EquipmentSchedule.book` | `EquipmentUnavailable` |
| I3 | Не можна бронювати в минулому | `EquipmentSchedule.book` | `InvalidTimeSlot` |
| I4 | Стан змінюється лише за дозволеними переходами | `Booking._move` | `InvalidStateTransition` |

### Переходи стану

```
CONFIRMED ──cancel────▶ CANCELLED
CONFIRMED ──complete──▶ COMPLETED
CONFIRMED ──no_show───▶ NO_SHOW
(CANCELLED, COMPLETED, NO_SHOW — кінцеві, виходів немає)
```

## 7.6 Порт і адаптер

`ScheduleRepository` (`domain/ports.py`) оголошує `get` і `save`. Домен залежить лише від цього інтерфейсу. `InMemoryScheduleRepository` (`adapters/memory.py`) зберігає глибокі копії агрегатів, тож зміна без `save` не потрапляє до сховища, як у реальній БД. Заміна на PostgreSQL означає новий адаптер без змін у домені. Тест `test_domain_does_not_import_infrastructure` перевіряє, що домен не імпортує адаптери та інфраструктурні бібліотеки.

## 7.7 Відповідність вимогам завдання

| Вимога | Тести |
|---|---|
| Коректне створення | `test_create_valid_booking` |
| Недопустиме значення | `test_invalid_timeslot_rejected`, `test_naive_datetime_rejected` |
| Порушення інваріанта | `test_overlap_violates_I1`, `test_maintenance_violates_I2`, `test_past_booking_violates_I3` |
| Заборонений перехід | `test_forbidden_transition_from_final_state`, `test_completed_cannot_be_cancelled`, `test_no_show_then_complete_forbidden` |
| Подія після успішної операції | `test_event_after_successful_booking`, `test_events_on_cancel_and_complete`, `test_no_event_on_failed_operation` |
| Збереження та отримання | `test_repository_save_and_get`, `test_repository_isolates_aggregate_state`, `test_invariant_holds_after_reload` |
