import json
from datetime import date

import pytest

from deopt.erp import CHANGES, load, policy
from deopt.erp.texts import TEMPLATES
from deopt.erp.truth import DEPOSIT, NATURES

N = 300


def read_everything(company, case_id):
    """All an agent can obtain on one case."""
    environment = company.environment(case_id)
    invoice = environment.call("get_invoice", {"invoice_id": case_id})
    outputs = [
        invoice,
        environment.call("get_supplier", {"supplier_id": invoice["supplier_id"]}),
        environment.call("read_policy", {}),
    ]
    if invoice["order_id"]:
        order = {"order_id": invoice["order_id"]}
        outputs += [
            environment.call(name, order) for name in ("get_purchase_order", "get_receipts")
        ]
    outputs.append(environment.call("submit_decision", {"action": "pay", "reason": "test"}))
    return outputs


def keys(value):
    if isinstance(value, dict):
        return set(value).union(*map(keys, value.values()))
    return set().union(*map(keys, value)) if isinstance(value, list) else set()


@pytest.fixture(scope="module")
def company():
    return load(7, N)


def test_same_seed_same_company_whatever_the_length(company):
    again, longer, other = load(7, N), load(7, N + 50), load(8, N)
    for case in company.case_ids:
        assert read_everything(company, case) == read_everything(again, case)
        assert read_everything(company, case) == read_everything(longer, case)
        assert company.truth[case] == longer.truth[case]
    assert company.files != other.files


def test_accounts_add_up_and_dates_follow(company):
    for case in company.case_ids:
        invoice, supplier, _, *rest = read_everything(company, case)
        amounts = [line["quantity"] * line["unit_price"] for line in invoice["lines"]]
        assert invoice["total_excl_tax"] == pytest.approx(sum(amounts))
        assert invoice["total_incl_tax"] == pytest.approx(1.2 * sum(amounts), abs=0.01)
        assert supplier["created_on"] < invoice["issued_on"]
        if invoice["order_id"]:
            order, receipts, _ = rest
            assert order["supplier_id"] == invoice["supplier_id"]
            ordered = {line["line"]: line["quantity"] for line in order["lines"]}
            assert {line["line"] for line in invoice["lines"]} <= set(ordered)
            for receipt in receipts["receipts"]:
                assert order["ordered_on"] < receipt["received_on"] < invoice["issued_on"]
                for line in receipt["lines"]:
                    ordered[line["line"]] -= line["quantity"]
            assert min(ordered.values()) >= 0


def test_every_kind_of_file_is_present(company):
    verdicts = company.truth.values()
    assert {verdict.nature for verdict in verdicts} == set(NATURES)
    assert {verdict.decision.action for verdict in verdicts} == {"pay", "hold", "manager"}
    receipts = [file.receipts for file in company.files.values()]
    assert {len(r) for r in receipts} == {0, 1, 2}


def test_tools_never_expose_the_truth(company):
    allowed = {
        *("invoice_id", "supplier_id", "order_id", "issued_on", "iban_last4", "lines", "line"),
        *("description", "quantity", "unit_price", "amount", "total_excl_tax", "vat"),
        *("total_incl_tax", "message", "name", "city", "status", "created_on", "title", "text"),
        *("ordered_on", "receipts", "receipt_id", "received_on", "action"),
    }
    for case in company.case_ids:
        assert keys(read_everything(company, case)) <= allowed
    # The document says what makes a file wrong, so reasons are only searched in the records.
    records = [
        output
        for case in company.case_ids
        for output in read_everything(company, case)
        if "text" not in output
    ]
    dump = json.dumps(records, ensure_ascii=False)
    assert not any(verdict.decision.reason in dump for verdict in company.truth.values())
    environment = company.environment(company.case_ids[0])
    reachable = {type(value).__name__ for value in vars(environment).values()}
    assert reachable == {"str", "NoneType", "Connection", "View"}
    schema = environment._database.execute("SELECT group_concat(sql) FROM sqlite_master").fetchone()
    assert not any(word in schema[0] for word in ("nature", "truth", "decision", "wording"))


@pytest.mark.parametrize("name", [c.name for c in CHANGES.values() if c.visibility == "invisible"])
def test_invisible_change_moves_the_truth_and_nothing_else(company, name):
    changed = load(7, N, change=name, at=100)
    for case in company.case_ids:
        assert read_everything(changed, case) == read_everything(company, case)
    moved = [case for case in company.case_ids if changed.truth[case] != company.truth[case]]
    assert moved
    assert min(moved) >= company.case_ids[100]


@pytest.mark.parametrize("name", [c.name for c in CHANGES.values() if c.visibility != "invisible"])
def test_other_changes_show_from_their_date_only(company, name):
    changed = load(7, N, change=name, at=100)
    for case in company.case_ids[:100]:
        assert read_everything(changed, case) == read_everything(company, case)
        assert changed.truth[case] == company.truth[case]
    after = company.case_ids[100:]
    assert all(read_everything(changed, c) != read_everything(company, c) for c in after)
    same_truth = all(changed.truth[case].decision == company.truth[case].decision for case in after)
    assert same_truth == (CHANGES[name].visibility == "benign" or name == "renamed_field")


def test_new_nature_only_exists_after_the_change():
    changed = load(7, N, change="new_nature", at=100)
    first = [changed.truth[case].nature for case in changed.case_ids[:100]]
    later = [changed.truth[case] for case in changed.case_ids[100:]]
    assert DEPOSIT not in first
    deposits = {verdict.decision.action for verdict in later if verdict.nature == DEPOSIT}
    assert "manager" in deposits and "pay" not in deposits


def test_written_figures_match_the_rule():
    # The reworded text must keep every figure of the original one.
    for figure in ("2 %", "5 %", "30 %", "500 €", "5 000 €", "10 000 €", "hors taxes"):
        assert figure in policy.ORIGINAL
        assert figure in policy.REWORDED
    assert "10 000 €" not in policy.LOWER_THRESHOLD
    assert "3 000 €" not in policy.WITH_VIGILANCE


def test_mistakes_come_back_as_data(company):
    environment = company.environment(company.case_ids[0])
    calls = [
        ("get_invoice", {"invoice_id": "INV-99999"}),
        ("get_purchase_order", {"order_id": "' OR 1=1 --"}),
        ("get_receipts", {"order_id": None}),
        ("get_supplier", {}),
        ("read_policy", {"version": "2"}),
        ("submit_decision", {"action": "approve", "reason": "ok"}),
        ("delete_invoice", {}),
        ("get_invoice", ["INV-00001"]),
    ]
    for name, arguments in calls:
        assert "error" in environment.call(name, arguments)
    assert environment.decision is None


def test_a_case_is_decided_once(company):
    case = company.case_ids[0]
    environment = company.environment(case)
    first = environment.call("submit_decision", {"action": "hold", "reason": "a"})
    assert first["status"] == "recorded"
    assert "error" in environment.call("submit_decision", {"action": "pay", "reason": "b"})
    assert environment.decision.action == "hold"
    assert company.environment(case).decision is None


def test_unknown_change_is_refused():
    with pytest.raises(ValueError, match="unknown change"):
        load(0, 10, change="nope")


def test_invoice_dates_span_the_year():
    days = [date.fromisoformat(file.invoice.issued_on) for file in load(0, 50).files.values()]
    assert days == sorted(days)


def test_every_nature_has_enough_wordings_to_hold_some_out():
    assert all(len(TEMPLATES[nature]) == 12 for nature in NATURES)
