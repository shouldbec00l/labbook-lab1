"""Власна контрактна перевірка (аналог Pact без брокера).

Файл очікувань споживача: contracts/booking-client.expectations.json.
Відповідь провайдера порівнюють із матчерами лише для тих полів, які споживач використовує;
зайві (нові необов'язкові) поля контракт не ламають.
"""
import json, re, threading, urllib.request, urllib.error
from ..api.http import build_service, make_server

TYPES = {"string": str, "integer": int, "number": (int, float), "boolean": bool, "object": dict, "array": list}
LEAF = {"type", "value", "regex"}


def match(actual, spec, path="body") -> list[str]:
    """Повертає перелік розбіжностей (порожній — відповідність)."""
    if isinstance(spec, dict) and spec.keys() & LEAF:
        if "value" in spec and actual != spec["value"]:
            return [f"{path}: очікувано {spec['value']!r}, отримано {actual!r}"]
        if "type" in spec:
            t = TYPES[spec["type"]]
            if isinstance(actual, bool) and spec["type"] != "boolean" or not isinstance(actual, t):
                return [f"{path}: очікувано тип {spec['type']}, отримано {type(actual).__name__} ({actual!r})"]
        if "regex" in spec and not (isinstance(actual, str) and re.search(spec["regex"], actual)):
            return [f"{path}: {actual!r} не відповідає {spec['regex']!r}"]
        return []
    if isinstance(spec, dict):
        if not isinstance(actual, dict):
            return [f"{path}: очікувано об'єкт, отримано {type(actual).__name__}"]
        out = []
        for k, sub in spec.items():
            if k not in actual:
                out.append(f"{path}.{k}: поле відсутнє")
            else:
                out += match(actual[k], sub, f"{path}.{k}")
        return out
    return [] if actual == spec else [f"{path}: очікувано {spec!r}, отримано {actual!r}"]


def load(path):
    return json.loads(open(path, encoding="utf-8").read())


def apply_state(name: str):
    """Налаштування стану провайдера для кожної взаємодії."""
    import datetime as dt
    now = dt.datetime(2026, 12, 1, 8, 0, tzinfo=dt.timezone.utc)
    svc = build_service(clock=lambda: now, equipment=(("microscope-1", False),))
    S = dt.datetime(2026, 12, 1, 10, 0, tzinfo=dt.timezone.utc)
    E = dt.datetime(2026, 12, 1, 11, 0, tzinfo=dt.timezone.utc)
    if name == "обладнання microscope-1 існує без бронювань":
        pass
    elif name == "бронювання bk-1 підтверджене":
        svc.create("microscope-1", "u1", S, E)
    elif name == "бронювання bk-1 скасоване":
        svc.create("microscope-1", "u1", S, E); svc.change_status("microscope-1", "bk-1", "cancelled")
    elif name == "обладнання microscope-9 не існує":
        pass
    else:
        raise KeyError(name)
    return svc


def verify_interaction(inter: dict, make_service=apply_state) -> list[str]:
    """Відтворює очікувану взаємодію на реальному HTTP-провайдері й повертає розбіжності."""
    svc = make_service(inter["provider_state"])
    srv = make_server(svc)
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()
    try:
        req = inter["request"]
        data = json.dumps(req["body"]).encode() if "body" in req else None
        r = urllib.request.Request(f"http://127.0.0.1:{srv.server_address[1]}{req['path']}", data=data,
                                   method=req["method"], headers={"Content-Type": "application/json"})
        try:
            resp = urllib.request.urlopen(r, timeout=5); status, headers, raw = resp.status, resp.headers, resp.read()
        except urllib.error.HTTPError as e:
            status, headers, raw = e.code, e.headers, e.read()
        exp, problems = inter["response"], []
        if status != exp["status"]:
            problems.append(f"статус: очікувано {exp['status']}, отримано {status}")
        for h, spec in exp.get("headers", {}).items():
            problems += match(headers.get(h), spec, f"заголовок {h}")
        if "body" in exp:
            try:
                problems += match(json.loads(raw), exp["body"])
            except ValueError:
                problems.append("тіло відповіді не є JSON")
        return problems
    finally:
        srv.shutdown(); srv.server_close()


def verify_all(path, make_service=apply_state) -> dict[str, list[str]]:
    return {i["description"]: verify_interaction(i, make_service) for i in load(path)["interactions"]}
