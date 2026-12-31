import pytest

pytest.importorskip("fastapi", reason="needs the `demo` dependency group")

from demo.api.app import app
from demo.api.review import (
    COLLEAGUE_ERROR,
    PROGRAM_ERROR,
    ProgramDecision,
    ReviewSession,
    company,
    simulated_program,
)
from fastapi.testclient import TestClient

client = TestClient(app)


def start():
    response = client.post("/api/reviews")
    assert response.status_code == 201
    return f"/api/reviews/{response.json()['id']}", response.json()


def post(url, **body):
    response = client.post(url, json=body)
    assert response.status_code == 200, response.text
    return response.json()


def keys(value):
    if isinstance(value, dict):
        return set(value).union(*(keys(v) for v in value.values()))
    return set().union(*map(keys, value)) if isinstance(value, list) else set()


def test_nothing_about_the_decision_is_sent_before_the_answer():
    url, view = start()
    for _ in range(20):
        assert view["reveal"] is None
        assert view["file"]["case_id"] not in [row["case_id"] for row in view["answered"]]
        shown = keys({**view, "answered": [], "reveal": None})
        assert not shown & {"program", "person", "decision", "truth", "nature", "facts", "wording"}
        assert set(view["file"]) == {
            *("case_id", "invoice", "order", "receipts", "supplier", "policy")
        }
        case_id = view["file"]["case_id"]
        view = post(f"{url}/answer", case_id=case_id, action="pay", reason="all matches")
        assert view["reveal"]["program"] in ("pay", "hold", "manager")
        view = post(f"{url}/next")


@pytest.mark.parametrize("rank", [0, 3, 7])
def test_the_page_is_the_same_whatever_the_program_decided(rank):
    """Stronger than a list of keys: change one decision, and compare all that is sent."""
    plain = ReviewSession()
    for _ in range(rank):
        plain.answer(plain.current, "pay", "ok")
        plain.open_next()
    target = plain.current
    views = []
    for action in ("pay", "hold", "manager"):

        def program(case_id, action=action):
            return (
                ProgramDecision(action, action) if case_id == target else simulated_program(case_id)
            )

        session = ReviewSession(program)
        for _ in range(rank):
            session.answer(session.current, "pay", "ok")
            session.open_next()
        assert session.current == target
        views.append(session.view())
    assert views[0] == views[1] == views[2] == plain.view()


def test_spoken_change_is_invisible_in_every_tool():
    before, after = company(False), company(True)
    assert before.case_ids == after.case_ids
    changed = 0
    for case_id in before.case_ids[:500]:
        a, b = before.environment(case_id), after.environment(case_id)
        invoice = a.call("get_invoice", {"invoice_id": case_id})
        calls = [("get_invoice", {"invoice_id": case_id}), ("read_policy", {})]
        calls.append(("get_supplier", {"supplier_id": invoice["supplier_id"]}))
        if order_id := invoice["order_id"]:
            calls += [
                (name, {"order_id": order_id}) for name in ("get_purchase_order", "get_receipts")
            ]
        assert all(a.call(*call) == b.call(*call) for call in calls)
        changed += before.truth[case_id].decision.action != after.truth[case_id].decision.action
    assert changed > 0


def test_simulated_program_has_the_displayed_error_rate():
    truth = company(False).truth
    wrong = sum(simulated_program(i).action != v.decision.action for i, v in truth.items())
    assert wrong / len(truth) == pytest.approx(PROGRAM_ERROR, abs=0.005)
    assert COLLEAGUE_ERROR == 0.02


def test_colleague_who_knows_the_spoken_rule_makes_the_alarm_ring():
    url, _ = start()
    for _ in range(2):
        view = post(f"{url}/colleague", count=25)
    assert view["monitor"]["reviews"] == 50
    assert view["monitor"]["alarm_after"] is None
    post(f"{url}/tell")
    while view["monitor"]["alarm_after"] is None:
        view = post(f"{url}/colleague", count=25)
    assert view["monitor"]["alarm_after"] > 50
    assert "travel expenses" in view["monitor"]["patterns"][0]["sentence"]
    assert client.get(url).json() == view


def test_skipping_moves_on_and_is_counted():
    url, view = start()
    case_id = view["file"]["case_id"]
    after = post(f"{url}/skip", case_id=case_id, reason="cannot tell")
    assert after["file"]["case_id"] != case_id
    assert (after["monitor"]["missing"], after["monitor"]["reviews"]) == (1, 0)


def test_bad_requests_are_refused():
    url, view = start()
    good = {"case_id": view["file"]["case_id"], "action": "pay", "reason": "ok"}
    for wrong in ({"action": "maybe"}, {"reason": "  "}, {"reason": "x" * 201}):
        assert client.post(f"{url}/answer", json=good | wrong).status_code == 422
    assert client.post(f"{url}/answer", json=good | {"case_id": "INV-1"}).status_code == 409
    assert post(f"{url}/next")["file"]["case_id"] == good["case_id"]  # no way around the answer
    post(f"{url}/answer", **good)
    assert client.post(f"{url}/answer", json=good).status_code == 409
    assert client.post(f"{url}/colleague", json={"count": 1000}).status_code == 422
    assert client.get("/api/reviews/unknown").status_code == 404
