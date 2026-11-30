import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent / "src"))
sys.stdout.reconfigure(encoding="utf-8")
from labbook.saga.demo import s1, s2, s3, s4
for f in (s1, s2, s3, s4):
    f()
print("\nУсі перевірки пройдено.")
