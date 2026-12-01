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

## Коротко

Університетські лабораторії мають дороге обладнання (мікроскопи, 3D-принтери, спектрометри), яке резервують через месенджери та таблиці. Наслідок: подвійні бронювання, простій та відсутність обліку. LabBook дає єдиний календар бронювань, правила доступу та сповіщення.

## Запуск тестів (ЛР2)

Потрібен Python 3.10+ та pytest.

```bash
pip install pytest
python -m pytest -v
```

Налаштування шляху до `src` задано в `pytest.ini`. Очікуваний результат: `51 passed` (25 тестів домену, 13 тестів Saga, 13 тестів розрахунку).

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
