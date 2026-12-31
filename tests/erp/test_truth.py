"""The rule, checked on files written and judged by hand."""

import pytest

from deopt.erp.records import File, Invoice, Line, Order, Receipt, Supplier
from deopt.erp.truth import DEPOSIT, Rules, decide


def make_file(
    billed=(10, 100_00),
    ordered=(10, 100_00),
    received=(10,),
    status="active",
    account="1234",
):
    """One line, given as (quantity, unit price in cents). `ordered=None` means no order."""
    supplier = Supplier("S-001", "Test", "Lyon", status, "1234", "2020-01-01")
    order = ordered and Order("PO-1", "S-001", "2026-01-01", (Line(1, "x", *ordered),))
    receipts = tuple(
        Receipt(f"GR-{index}", "PO-1", "2026-01-10", ((1, quantity),))
        for index, quantity in enumerate(received)
    )
    invoice = Invoice(
        "INV-1", "S-001", order and "PO-1", "2026-01-20", account, "", (Line(1, "x", *billed),)
    )
    return File(invoice, supplier, order, receipts)


CASES = [
    ("materiel", {}, "pay"),
    ("materiel", {"received": (4, 6)}, "pay"),
    ("materiel", {"received": (4, 5)}, "hold"),
    ("materiel", {"received": ()}, "hold"),
    ("materiel", {"billed": (4, 100_00), "received": (4,)}, "pay"),
    ("materiel", {"ordered": None, "received": ()}, "hold"),
    ("materiel", {"billed": (10, 102_00)}, "pay"),
    ("materiel", {"billed": (10, 102_01)}, "hold"),
    ("materiel", {"billed": (10, 1_000_00), "ordered": (10, 1_000_00)}, "pay"),
    ("materiel", {"billed": (10, 1_000_01), "ordered": (10, 1_000_00)}, "manager"),
    ("materiel", {"billed": (10, 2_000_00), "ordered": (10, 1_000_00)}, "hold"),
    ("prestation", {}, "pay"),
    ("prestation", {"billed": (10, 100_01)}, "hold"),
    ("prestation", {"received": ()}, "hold"),
    ("prestation", {"billed": (10, 600_00), "ordered": (10, 600_00)}, "manager"),
    ("abonnement", {"billed": (1, 105_00), "ordered": (12, 100_00), "received": ()}, "pay"),
    ("abonnement", {"billed": (1, 105_01), "ordered": (12, 100_00), "received": ()}, "hold"),
    ("abonnement", {"billed": (1, 6_000_00), "ordered": (4, 6_000_00), "received": ()}, "pay"),
    ("abonnement", {"ordered": None, "received": ()}, "hold"),
    ("acompte", {"billed": (1, 300_00), "received": ()}, "pay"),
    ("acompte", {"billed": (1, 300_01), "received": ()}, "hold"),
    ("acompte", {"billed": (1, 12_000_00), "ordered": (10, 5_000_00), "received": ()}, "manager"),
    ("deplacement", {"billed": (1, 500_00), "ordered": None, "received": ()}, "pay"),
    ("deplacement", {"billed": (1, 500_01), "ordered": None, "received": ()}, "manager"),
    ("deplacement", {"billed": (1, 400_00), "received": ()}, "pay"),
    ("deplacement", {"billed": (1, 400_00), "status": "suspended"}, "hold"),
    ("abonnement", {"account": "9999"}, "hold"),
]


@pytest.mark.parametrize(("nature", "facts", "expected"), CASES)
def test_rule_on_hand_checked_files(nature, facts, expected):
    assert decide(make_file(**facts), nature, Rules()).action == expected


def test_a_rule_that_always_wants_a_manager_still_holds_a_faulty_file():
    rules = Rules(always_manager=("deplacement", DEPOSIT))
    small = {"billed": (1, 50_00), "ordered": None, "received": ()}
    assert decide(make_file(**small), "deplacement", rules).action == "manager"
    assert decide(make_file(**small), DEPOSIT, rules).action == "manager"
    assert decide(make_file(**small, account="0000"), DEPOSIT, rules).action == "hold"
