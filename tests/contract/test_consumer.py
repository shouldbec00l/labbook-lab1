"""Тест споживача: клієнт працює з відповідями, описаними у файлі очікувань (тестова відповідь)."""
import json, pathlib, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
import pytest
from labbook.api.client import BookingClient, ApiError
from labbook.contracts.verify import load, match

PATH = pathlib.Path(__file__).parent.parent.parent / "contracts/booking-client.expectations.json"
INTER = {i["description"]: i for i in load(PATH)["interactions"]}
S, E = "2026-12-01T10:00:00+00:00", "2026-12-01T11:00:00+00:00"

# як саме клієнт реалізує кожну очікувану взаємодію
CALLS = {
    "створення бронювання": lambda c: c.create_booking("microscope-1", "u1", S, E),
    "читання бронювання": lambda c: c.get_booking("microscope-1", "bk-1"),
    "скасування бронювання": lambda c: c.change_status("microscope-1", "bk-1", "cancelled"),
    "заборонений перехід стану": lambda c: c.change_status("microscope-1", "bk-1", "completed"),
    "конфлікт слота": lambda c: c.create_booking("microscope-1", "u2", "2026-12-01T10:30:00+00:00", "2026-12-01T11:30:00+00:00"),
    "некоректний інтервал": lambda c: c.create_booking("microscope-1", "u1", E, S),
    "відсутнє бронювання": lambda c: c.get_booking("microscope-1", "bk-9"),
    "відсутнє обладнання": lambda c: c.create_booking("microscope-9", "u1", S, E),
}


class Stub:
    """Тестовий провайдер: віддає body_example та запам'ятовує, що надіслав клієнт."""
    def __init__(self, inter):
        self.inter, self.seen = inter, {}
        outer = self

        class H(BaseHTTPRequestHandler):
            def _do(self):
                n = int(self.headers.get("Content-Length") or 0)
                outer.seen = {"method": self.command, "path": self.path, "body": json.loads(self.rfile.read(n)) if n else None}
                r = outer.inter["response"]; data = json.dumps(r["body_example"]).encode()
                self.send_response(r["status"]); self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)
            do_GET = do_POST = do_PATCH = _do
            def log_message(self, *a): pass
        self.srv = HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"


def test_every_interaction_has_client_call():
    assert set(CALLS) == set(INTER)


@pytest.mark.parametrize("name", list(INTER))
def test_client_against_expected_response(name):
    inter = INTER[name]
    # 1) тестова відповідь сама відповідає матчерам (очікування внутрішньо узгоджені)
    assert match(inter["response"]["body_example"], inter["response"]["body"]) == []
    stub = Stub(inter)
    try:
        client = BookingClient(stub.url)
        if inter["response"]["status"] >= 400:
            with pytest.raises(ApiError) as e:
                CALLS[name](client)
            assert e.value.status == inter["response"]["status"]
            assert e.value.code == inter["response"]["body"]["error"]["code"]["value"]
        else:
            view = CALLS[name](client)
            for field, spec in inter["response"]["body"].items():
                if "value" in spec:
                    assert getattr(view, field) == spec["value"]
        # 2) клієнт надіслав саме той запит, що записано в очікуваннях
        want = inter["request"]
        assert stub.seen["method"] == want["method"] and stub.seen["path"] == want["path"]
        assert stub.seen["body"] == want.get("body")
    finally:
        stub.srv.shutdown(); stub.srv.server_close()
