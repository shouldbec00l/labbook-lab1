"""Мікробенчмарк (ВИМІРЯНО на цій машині, в пам'яті, без мережі й БД).

Показує чутливість часу операції book() та циклу get->book->save до кількості
бронювань в агрегаті EquipmentSchedule (ризик із ADR-0002).
"""
import sys, pathlib, statistics, time
sys.path.insert(0, str(pathlib.Path(__file__).parent / "src"))
sys.stdout.reconfigure(encoding="utf-8")
from datetime import datetime, timedelta, timezone
from labbook.domain import EquipmentSchedule, EquipmentId, BookingId, UserId, TimeSlot
from labbook.adapters.memory import InMemoryScheduleRepository

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)
EQ = EquipmentId("e1")


def build(n):
    s = EquipmentSchedule(EQ)
    t = NOW + timedelta(days=1)
    for i in range(n):
        st = t + timedelta(hours=i)
        s.book(BookingId(f"b{i}"), UserId("u"), TimeSlot(st, st + timedelta(minutes=30)), NOW)
    s.pull_events()
    return s, t + timedelta(hours=n + 1)


def med(fn, reps):
    xs = []
    for _ in range(reps):
        t0 = time.perf_counter(); fn(); xs.append((time.perf_counter() - t0) * 1000)
    return statistics.median(xs), max(xs)


print(f"Python {sys.version.split()[0]}; значення в мс; медіана та максимум; ВИМІРЯНО в пам'яті, без мережі й БД")
print(f"{'бронювань в агрегаті':>22}{'book() мед':>14}{'book() макс':>14}{'get+book+save мед':>20}")
for n in (100, 1000, 5000, 20000):
    s, free = build(n)
    k = [0]
    def one():
        k[0] += 1
        st = free + timedelta(hours=k[0] * 2)
        s.book(BookingId(f"x{k[0]}"), UserId("u"), TimeSlot(st, st + timedelta(minutes=30)), NOW)
    m1, x1 = med(one, 50)
    repo = InMemoryScheduleRepository(); s2, free2 = build(n); repo.save(s2); j = [0]
    def cycle():
        j[0] += 1
        a = repo.get(EQ); st = free2 + timedelta(hours=j[0] * 2)
        a.book(BookingId(f"y{j[0]}"), UserId("u"), TimeSlot(st, st + timedelta(minutes=30)), NOW); repo.save(a)
    m2, _ = med(cycle, 10 if n >= 5000 else 30)
    print(f"{n:>22}{m1:>14.3f}{x1:>14.3f}{m2:>20.3f}")
