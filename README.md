# LabBook — система бронювання спільного лабораторного обладнання

Лабораторна робота №1: вимоги, архітектурні стилі та C4.
Тема обрана для всіх чотирьох лабораторних робіт.

## Структура репозиторію

| Файл | Вміст |
|---|---|
| `01-system.md` | Проблема, межі системи, ролі, сценарії використання |
| `02-complexity.md` | Суттєва та випадкова складність |
| `03-quality-scenarios.md` | Три вимірювані сценарії якості та способи перевірки |
| `04-c4.md` | C4 System Context і Container, відповідальність контейнерів |
| `diagrams/c4-context.mmd`, `diagrams/c4-container.mmd` | Вихідні файли діаграм (Mermaid) |
| `diagrams/c4-context.svg`, `diagrams/c4-container.svg` | Експорт діаграм |
| `05-comparison.md` | Порівняння модульного моноліту та мікросервісів |
| `adr/0001-modular-monolith.md` | ADR |
| `06-conclusion.md` | Висновок і перевірка узгодженості |
| `07-ddd.md` | ЛР2: піддомени, контексти, словник, модель, інваріанти |
| `diagrams/context-map.*` | Карта контекстів |
| `adr/0002-ddd-core-ports-adapters.md` | ADR про агрегат і порти/адаптери |
| `src/labbook/` | Доменне ядро (`domain/`) і адаптер у пам'яті (`adapters/`) |
| `tests/` | Тести домену та Saga |
| `08-saga.md` | ЛР3: процес, контракти, стани, перевірки, обмеження |
| `diagrams/saga-sequence.*` | Діаграма послідовності Saga |
| `adr/0003-orchestrated-saga.md` | ADR про оркестровану Saga |
| `src/labbook/saga/` | Контракти, учасники, оркестратор, демонстрація |
| `results/saga-runs.txt` | Журнали та результати чотирьох перевірок |
| `09-evaluation.md` | ЛР4: ризики, критерії, розрахунок, чутливість, вигоди й витрати |
| `data/alternatives.json`, `run_evaluation.py`, `src/labbook/evaluation/` | Дані (синтетичні), скрипт і формули розрахунку |
| `benchmark_booking.py`, `results/benchmark.txt` | Мікробенчмарк агрегату (виміряно в пам'яті) |
| `results/evaluation.txt`, `results/evaluation.csv` | Результати розрахунку |
| `diagrams/evaluation-chart.*` | Графік оцінок J і чутливості |
| `adr/0004-deployment-configuration.md` | Підсумковий ADR |
| `10-api.md` | ЛР5: ресурс, операції, REST/gRPC/GraphQL, контрактні перевірки, несумісна зміна |
| `openapi.yaml` | Контракт API (OpenAPI 3.1.1) |
| `src/labbook/api/` | Сервіс застосунку, HTTP-адаптер, клієнт |
| `src/labbook/contracts/`, `contracts/booking-client.expectations.json` | Верифікатор і файл очікувань споживача |
| `run_server.py`, `run_client_scenario.py`, `run_contract_check.py` | Запуск сервера, клієнтського сценарію, контрактної перевірки |
| `results/client-scenario.txt`, `results/contract-*.txt` | Журнали сценарію та контрактних перевірок до/після несумісної зміни |
| `adr/0005-rest-api.md` | ADR про REST і контрактні перевірки |

## Коротко

Університетські лабораторії мають дороге обладнання (мікроскопи, 3D-принтери, спектрометри), яке резервують через месенджери та таблиці. Наслідок: подвійні бронювання, простій та відсутність обліку. LabBook дає єдиний календар бронювань, правила доступу та сповіщення.

## Запуск тестів (ЛР2)

Потрібен Python 3.11+ та pytest (для ЛР5 також jsonschema і pyyaml).

```bash
pip install pytest jsonschema pyyaml
python -m pytest -v
```

Налаштування шляху до `src` задано в `pytest.ini`. Очікуваний результат: `114 passed` (25 домен, 13 Saga, 13 розрахунок, 63 тести API та контрактів).

## Запуск Saga (ЛР3)

```bash
python run_saga_demo.py              # стани, журнали й перевірки чотирьох сценаріїв
python run_saga_demo.py > results/saga-runs.txt   # зберегти результат у файл
python -m pytest tests/test_saga.py -v            # автоматичні тести Saga
```

Симуляція працює в одному процесі й не зберігає стан після перезапуску (див. `08-saga.md`, розділ 8.7).

## Запуск оцінювання (ЛР4)

```bash
python run_evaluation.py             # таблиці втрат, J для двох наборів ваг, чутливість
python benchmark_booking.py          # виміряна залежність часу від кількості бронювань
python -m pytest tests/test_scoring.py -v
```

Увага: значення в `data/alternatives.json` синтетичні, а результати `benchmark_booking.py` залежать від комп'ютера.

## API та контракти (ЛР5)

**Версії інструментів, на яких виконано роботу:** Python 3.13.18, pytest 9.1.1, jsonschema 4.26.0, PyYAML 6.0.3, OpenAPI 3.1.1. Сервер і клієнт використовують лише стандартну бібліотеку; сторонні пакети потрібні тестам.

```bash
pip install pytest jsonschema pyyaml
python run_server.py                  # локальний сервер на http://127.0.0.1:8080
python run_client_scenario.py         # завершений сценарій через API (сервер піднімається сам)
python run_contract_check.py          # перевірка провайдера за очікуваннями клієнта (код виходу 1 при порушенні)
python -m pytest tests/test_api.py tests/test_client_scenario.py tests/contract -v
```

Приклад запиту до запущеного сервера (PowerShell: `curl.exe`):

```bash
curl -X POST http://127.0.0.1:8080/equipment/microscope-1/bookings \
  -H "Content-Type: application/json" \
  -d '{"user_id":"u1","start":"2030-01-01T10:00:00+00:00","end":"2030-01-01T11:00:00+00:00"}'
```

Відтворення несумісної зміни: у `src/labbook/api/http.py` замініть ключ `"status"` на `"state"` у `booking_to_json`, запустіть `python run_contract_check.py` (очікується 3 порушення, код 1), поверніть ключ і запустіть знову (0 порушень).
