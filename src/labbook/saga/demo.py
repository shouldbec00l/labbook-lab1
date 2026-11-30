"""Запуск: python -m labbook.saga.demo  — виводить стани, журнали та перевірки 4 сценаріїв."""
from .world import build, request, state
from .orchestrator import SagaStatus


def show(title, before, after, log, checks):
    print(f"\n=== {title} ===")
    print("початковий стан:", before)
    print("кінцевий стан:  ", after)
    print("журнал:")
    for line in log:
        print("  " + line)
    for name, ok in checks:
        print(f"перевірка: {name}: {'OK' if ok else 'ПОМИЛКА'}")
        assert ok, name


def s1():
    o, b, q = build(); before = state(o, b, q)
    o.start(request()); after = state(o, b, q)
    show("1. Успішний процес", before, after, o.log,
         [("saga COMPLETED", after["saga"] == "COMPLETED"),
          ("слот підтверджено", after["bookings"] == [("b1", "confirmed")]),
          ("квоту списано 5 -> 3", after["quota_u1"] == 3.0)])


def s2():
    o, b, q = build(balance=1.0); before = state(o, b, q)
    o.start(request()); after = state(o, b, q)
    show("2. Відмова другого кроку з компенсацією", before, after, o.log,
         [("saga COMPENSATED", after["saga"] == "COMPENSATED"),
          ("слот скасовано", after["bookings"] == [("b1", "cancelled")]),
          ("квота без змін", after["quota_u1"] == 1.0)])


def s3():
    o, b, q = build(); before = state(o, b, q)
    r = request(); o.start(r); o.start(r)           # повтор команди старту
    from .contracts import ReserveSlot, ChargeQuota
    d1 = b.handle(ReserveSlot("s1", "s1:reserve", "b1", "microscope-1", "u1", r.start, r.end))
    d2 = q.handle(ChargeQuota("s1", "s1:charge", "u1", 2.0))  # повтор команд учасникам
    after = state(o, b, q)
    show("3. Повтор команд без повторного ефекту", before, after, o.log,
         [("повтор ReserveSlot позначено duplicate", d1.ok and d1.duplicate),
          ("повтор ChargeQuota позначено duplicate", d2.ok and d2.duplicate),
          ("одне бронювання", len(after["bookings"]) == 1),
          ("списано одноразово (5 -> 3)", after["quota_u1"] == 3.0),
          ("стан без змін COMPLETED", after["saga"] == "COMPLETED")])


def s4():
    o, b, q = build(balance=1.0); b.release_failures = 1; before = state(o, b, q)
    o.start(request()); mid = state(o, b, q)
    st = o.retry_compensation("s1"); after = state(o, b, q)
    print(f"\n(стан після невдалої компенсації: {mid})")
    show("4. Помилка компенсації з подальшим повтором", before, after, o.log,
         [("після збою COMPENSATION_PENDING", mid["saga"] == "COMPENSATION_PENDING"),
          ("після повтору COMPENSATED", st is SagaStatus.COMPENSATED),
          ("слот звільнено", after["bookings"] == [("b1", "cancelled")])])


if __name__ == "__main__":
    for f in (s1, s2, s3, s4):
        f()
    print("\nУсі перевірки пройдено.")
