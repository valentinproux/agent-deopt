from typing import get_args

import pytest

pytest.importorskip("fastapi", reason="needs the `demo` dependency group")

from demo.api.app import ChangeName, app
from demo.api.sessions import Sessions
from demo.api.simulation import CHANGES
from fastapi.testclient import TestClient

client = TestClient(app)


def start(seed=0):
    response = client.post("/api/simulations", json={"seed": seed})
    assert response.status_code == 201
    return f"/api/simulations/{response.json()['id']}", response.json()


def test_full_story_of_an_oral_change():
    url, _ = start()
    for _ in range(4):
        client.post(f"{url}/advance", json={"count": 100})
    changed = client.post(f"{url}/change", json={"name": "oral"}).json()
    assert changed["changes"] == [{"name": "oral", "index": 400}]
    for _ in range(16):
        last = client.post(f"{url}/advance", json={"count": 100}).json()
    assert [e["kind"] for e in last["events"]][:2] == ["audit", "rebuilt"]
    unmonitored, monitored = last["sides"]["unmonitored"], last["sides"]["monitored"]
    assert unmonitored["wrongly_paid"] > monitored["wrongly_paid"]
    assert unmonitored["reference_share"] == 0
    assert last["curve"][-1]["unmonitored"] == pytest.approx(unmonitored["wrongly_paid"])
    assert client.get(url).json() == last


def test_same_seed_replays_the_same_invoices():
    urls = [start(seed=7)[0] for _ in range(2)]
    first, second = (client.post(f"{u}/advance", json={"count": 50}).json() for u in urls)
    assert first["rows"] == second["rows"]


def test_bad_requests_are_refused():
    url, _ = start()
    assert client.post(f"{url}/advance", json={"count": 100_000}).status_code == 422
    assert client.post(f"{url}/change", json={"name": "nope"}).status_code == 422
    assert client.post(f"{url}/change", json={"name": "oral"}).status_code == 200
    assert client.post(f"{url}/change", json={"name": "oral"}).status_code == 409
    assert client.get("/api/simulations/unknown").status_code == 404


def test_api_accepts_every_change_of_the_simulation():
    assert set(get_args(ChangeName)) == set(CHANGES)


def test_sessions_are_bounded_in_number_and_in_idle_time():
    now = 0.0
    sessions = Sessions(limit=2, idle_seconds=10, clock=lambda: now)
    a, b = sessions.add("a"), sessions.add("b")
    sessions.get(a)
    c = sessions.add("c")  # evicts b, left alone the longest
    with pytest.raises(KeyError):
        sessions.get(b)
    now = 8.0
    sessions.get(c)
    now = 15.0
    with pytest.raises(KeyError):
        sessions.get(a)
    assert sessions.get(c) == "c"
    assert len(sessions) == 1
