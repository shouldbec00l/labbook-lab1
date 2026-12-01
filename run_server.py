"""Локальний сервер API: python run_server.py [порт]  (за замовчуванням 8080)."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent / "src"))
from labbook.api.http import build_service, make_server

port = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
srv = make_server(build_service(), port=port)
print(f"LabBook API: http://127.0.0.1:{port}  (обладнання: microscope-1, spectrometer-1 на обслуговуванні). Ctrl+C для зупинки")
try:
    srv.serve_forever()
except KeyboardInterrupt:
    pass
