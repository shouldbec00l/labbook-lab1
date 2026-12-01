"""Завершений сценарій через API: створити -> прочитати -> скасувати -> забронювати знову.
Сервер піднімається локально в цьому ж процесі (порт обирається автоматично)."""
import sys, pathlib, threading
from datetime import datetime, timedelta, timezone
sys.path.insert(0, str(pathlib.Path(__file__).parent / "src")); sys.stdout.reconfigure(encoding="utf-8")
from labbook.api.http import build_service, make_server
from labbook.api.client import BookingClient, ApiError

srv = make_server(build_service())
threading.Thread(target=srv.serve_forever, daemon=True).start()
c = BookingClient(f"http://127.0.0.1:{srv.server_address[1]}")
start = (datetime.now(timezone.utc) + timedelta(days=1)).replace(minute=0, second=0, microsecond=0)
s, e = start.isoformat(), (start + timedelta(hours=1)).isoformat()

b = c.create_booking("microscope-1", "u1", s, e);              print("1. створено:      ", b)
print("2. прочитано:     ", c.get_booking("microscope-1", b.id))
try:
    c.create_booking("microscope-1", "u2", s, e)
except ApiError as err:
    print("3. конфлікт слота:", err)
print("4. скасовано:     ", c.change_status("microscope-1", b.id, "cancelled"))
try:
    c.change_status("microscope-1", b.id, "completed")
except ApiError as err:
    print("5. заборонений перехід:", err)
print("6. слот знову вільний, нове бронювання:", c.create_booking("microscope-1", "u2", s, e))
srv.shutdown()
