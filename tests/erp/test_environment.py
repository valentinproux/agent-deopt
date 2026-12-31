import hashlib
import json
from datetime import date

import pytest

from deopt.erp import CHANGES, ERP_VERSION, load, policy
from deopt.erp.texts import WORDINGS, pool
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


def test_held_out_wordings_are_never_seen_in_training():
    train, test = (load(7, 600, wordings=split) for split in ("train", "test"))
    for nature in NATURES:
        assert len(WORDINGS[nature]) >= 30
        messages = [
            {wording.message for wording in (WORDINGS[nature][i] for i in pool(nature, split))}
            for split in ("train", "test")
        ]
        assert messages[0] and messages[1] and not messages[0] & messages[1]
        used = [
            {c.wordings[case] for case in c.case_ids if c.truth[case].nature == nature}
            for c in (train, test)
        ]
        assert used[0] <= set(pool(nature, "train")) and used[1] <= set(pool(nature, "test"))
    with pytest.raises(ValueError, match="unknown wordings"):
        load(7, 10, wordings="validation")


def test_no_structural_profile_belongs_to_one_nature():
    company = load(7, 2_000)
    seen = {nature: set() for nature in NATURES}
    for case, file in company.files.items():
        shape = (file.order is not None, bool(file.receipts), file.invoice.lines[0].quantity > 1)
        seen[company.truth[case].nature].add(shape)
    assert len({frozenset(shapes) for shapes in seen.values()}) == 1
    assert len(seen["materiel"]) == 6


def test_limits_are_probed_from_both_sides():
    company = load(7, 4_000)
    files = [(company.truth[case].nature, file) for case, file in company.files.items()]
    for limit in (500_00, 5_000_00, 10_000_00):
        gaps = [file.invoice.total - limit for _, file in files]
        assert 0 in gaps
        assert any(0 < gap < 2_000 for gap in gaps) and any(-2_000 < gap < 0 for gap in gaps)
    advances = [
        file.invoice.total * 100 - file.order.total * 30
        for nature, file in files
        if nature == "acompte" and file.order
    ]
    assert 0 in advances and any(0 < gap <= 200_00 for gap in advances)


def test_prices_stay_plausible(company):
    for case, file in company.files.items():
        if file.order and company.truth[case].nature != "deplacement":
            assert all(15_00 <= line.unit_price <= 5_100_00 for line in file.order.lines)


def test_text_that_says_nothing_started_has_no_receipt():
    company = load(7, 2_000)
    for case, file in company.files.items():
        if WORDINGS[company.truth[case].nature][company.wordings[case]].not_started:
            assert not file.receipts


def test_no_easy_clue_outside_the_text():
    for split in ("train", "test"):
        company = load(7, 4_000, wordings=split)
        cases = [(company.truth[case].nature, file) for case, file in company.files.items()]
        advances = [file for nature, file in cases if nature == "acompte"]
        assert sum(bool(file.receipts) for file in advances) > 0.1 * len(advances)
        travel = [file.invoice.total for nature, file in cases if nature == "deplacement"]
        assert sum(total > 1_000_00 for total in travel) > 0.1 * len(travel)
        for nature in NATURES:
            files = [file for n, file in cases if n == nature]
            assert any(not f.order and f.invoice.total < 500_00 for f in files)
            assert any(not f.order and f.invoice.total > 1_000_00 for f in files)
            assert any(
                f.order and f.invoice.lines[0].unit_price < 0.9 * f.order.lines[0].unit_price
                for f in files
            )


# Published results depend on these exact outputs. If this test fails on purpose, raise
# ERP_VERSION, record the new fingerprint and rerun every measure made on the old version.
FINGERPRINTS = {"3": "8b996278d0a95c64"}


def test_outputs_are_frozen():
    digest = hashlib.sha256()
    for change in (None, *CHANGES):
        company = load(911, 60, change=change, at=0 if change else None)
        for case in company.case_ids:
            verdict = company.truth[case]
            known = [read_everything(company, case), verdict.nature, verdict.decision.action]
            digest.update(json.dumps(known, ensure_ascii=False).encode())
    assert FINGERPRINTS[ERP_VERSION] == digest.hexdigest()[:16]
