import json, pathlib, threading
from datetime import datetime, timezone
import pytest, yaml
from jsonschema import Draft202012Validator
from labbook.api.http import build_service, handle, make_server

ROOT = pathlib.Path(__file__).parent.parent
NOW = datetime(2026, 12, 1, 8, 0, tzinfo=timezone.utc)
SPEC = yaml.safe_load((ROOT / "openapi.yaml").read_text(encoding="utf-8"))
S, E = "2026-12-01T10:00:00+00:00", "2026-12-01T11:00:00+00:00"


def schema_for(path_tpl, method, status):
    resp = SPEC["paths"][path_tpl][method.lower()]["responses"][str(status)]
    sch = resp.get("content", {}).get("application/json", {}).get("schema")
    return None if sch is None else {**sch, "components": SPEC["components"]}


def validate_schema(path_tpl, method, status, body):
    """Перевіряє тіло відповіді за схемою з openapi.yaml; кидає AssertionError при розбіжності."""
    sch = schema_for(path_tpl, method, status)
    assert sch is not None, f"у специфікації немає відповіді {status} для {method} {path_tpl}"
    errs = [e.message for e in Draft202012Validator(sch).iter_errors(body)]
    assert not errs, errs


@pytest.fixture
def svc():
    return build_service(clock=lambda: NOW, equipment=(("microscope-1", False), ("spectrometer-1", True)))


@pytest.fixture
def call(svc):
    def _call(method, path, body=None, raw=None):
        data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
        return handle(svc, method, path, data)
    return _call


@pytest.fixture
def server(svc):
    srv = make_server(svc)
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown(); srv.server_close()
