"""Перевірка провайдера за файлом очікувань споживача. Код виходу 1, якщо контракт порушено."""
import sys, pathlib
root = pathlib.Path(__file__).parent
sys.path.insert(0, str(root / "src")); sys.stdout.reconfigure(encoding="utf-8")
from labbook.contracts.verify import verify_all

res = verify_all(root / "contracts/booking-client.expectations.json")
bad = 0
for name, problems in res.items():
    print(f"{'OK  ' if not problems else 'FAIL'} {name}")
    for p in problems:
        print(f"       - {p}")
    bad += bool(problems)
print(f"\nВзаємодій: {len(res)}, порушень: {bad}")
sys.exit(1 if bad else 0)
