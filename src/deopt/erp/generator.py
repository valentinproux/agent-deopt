"""Deterministic invoices. Each case has its own random stream, so a case does not depend on `n`."""

from __future__ import annotations

import math
from dataclasses import replace
from datetime import date, timedelta

import numpy as np

from deopt.erp import texts
from deopt.erp.records import File, Invoice, Line, Order, Receipt, Supplier
from deopt.erp.truth import NATURES

START = date(2026, 1, 5)
INVOICES_PER_DAY = 25
NATURE_SHARES = (0.24, 0.20, 0.24, 0.18, 0.14)
NEW_NATURE_SHARE = 0.10
WRONG_ACCOUNT_SHARE = 0.03
PRICE_GAPS = (1.01, 1.03, 1.04, 1.08)
QUANTITIES = (1, 2, 3, 4, 5, 6, 8, 10, 12, 20)
WRONG_PRICE_SHARE = 0.18
SHORT_RECEIPT_SHARE = 0.15
PARTIAL_SHARE = 0.25
ADVANCES = (0.10, 0.20, 0.25, 0.30, 0.30, 0.40, 0.50)  # share of the first line of the order

_NAMES = ("Ateliers", "Groupe", "Maison", "Société", "Comptoir")
_SURNAMES = ("Varenol", "Brissemont", "Kerdaniel", "Oltessier", "Mirvaux", "Tanquelin", "Dormeval")


def make_suppliers(seed: int) -> list[Supplier]:
    rng = np.random.default_rng([seed, 0])
    names = [f"{name} {surname}" for surname in _SURNAMES for name in _NAMES]
    suspended = set(rng.choice(len(names), 2, replace=False).tolist())
    return [
        Supplier(
            supplier_id=f"S-{index + 1:03d}",
            name=name,
            city=str(rng.choice(texts.CITIES)),
            status="suspended" if index in suspended else "active",
            iban_last4=f"{rng.integers(10_000):04d}",
            created_on=(START - timedelta(days=int(rng.integers(60, 3_000)))).isoformat(),
        )
        for index, name in enumerate(names)
    ]


def make_case(
    seed: int, index: int, suppliers: list[Supplier], new_nature: str | None = None
) -> tuple[File, str, int]:
    """Return the file, its nature and the index of its wording."""
    rng = np.random.default_rng([seed, 1, index])
    nature = str(rng.choice(NATURES, p=NATURE_SHARES))
    if new_nature and rng.random() < NEW_NATURE_SHARE:
        nature = new_nature
    supplier = suppliers[rng.integers(len(suppliers))]
    issued = START + timedelta(days=index // INVOICES_PER_DAY)
    text = texts.write(rng, nature, issued.month - 1, f"{rng.integers(1_000, 10_000)}")

    ordered, billed, received = _quantities_and_prices(rng, nature, text)
    has_order = rng.random() < (0.5 if nature in ("deplacement", "depot_garantie") else 0.90)
    order, receipts = None, ()
    if has_order:
        order_id = f"PO-{index + 1:05d}"
        ordered_on = issued - timedelta(days=int(rng.integers(25, 90)))
        order = Order(order_id, supplier.supplier_id, ordered_on.isoformat(), ordered)
        receipts = _receipts(rng, order_id, issued, received)

    account = supplier.iban_last4
    if rng.random() < WRONG_ACCOUNT_SHARE:
        account = f"{(int(account) + int(rng.integers(1, 10_000))) % 10_000:04d}"
    invoice = Invoice(
        invoice_id=f"INV-{index + 1:05d}",
        supplier_id=supplier.supplier_id,
        order_id=order.order_id if order else None,
        issued_on=issued.isoformat(),
        iban_last4=account,
        message=text.message,
        lines=billed,
    )
    return File(invoice, supplier, order, receipts), nature, text.template


def _quantities_and_prices(
    rng: np.random.Generator, nature: str, text: texts.Text
) -> tuple[tuple[Line, ...], tuple[Line, ...], dict[int, int]]:
    """Order lines, invoice lines and received quantity by line number.

    Natures share the same shapes on purpose: with no receipt, an unpaid delivery, a subscription
    and an advance look alike, and only the text tells them apart.
    """
    cents = int(np.clip(rng.lognormal(np.log(2_500), 1.1), 80, 60_000) * 100)
    lines = _lines(rng, text.subject, cents)
    if nature == "deplacement":
        travel = int(np.clip(rng.lognormal(np.log(320), 0.7), 40, 2_500) * 100)
        return lines, (Line(1, text.description, 1, travel),), {}
    if nature == "acompte":
        first, *others = lines
        ordered = replace(first, quantity=math.ceil(first.quantity / rng.choice(ADVANCES)))
        return (ordered, *others), (replace(first, description=text.description),), {}

    gap = rng.choice(PRICE_GAPS) if rng.random() < WRONG_PRICE_SHARE else 1.0
    billed = tuple(
        replace(
            line,
            description=text.description if line.number == 1 else line.description,
            unit_price=round(line.unit_price * gap),
        )
        for line in lines
    )
    received = {line.number: line.quantity for line in lines}
    if rng.random() < SHORT_RECEIPT_SHARE:
        short = int(rng.integers(1, len(lines) + 1))
        received[short] = int(rng.integers(received[short]))
    # Some teams record a receipt for a subscription, even though none is expected.
    if rng.random() < (0.30 if nature in ("materiel", "prestation") else 0.65):
        received = {}

    ordered = lines
    if nature in ("materiel", "prestation") and rng.random() < PARTIAL_SHARE:
        ordered = tuple(
            replace(line, quantity=line.quantity + int(rng.integers(1, 3 * line.quantity + 2)))
            for line in lines
        )
    return ordered, billed, received


def _lines(rng: np.random.Generator, subject: str, cents: int) -> tuple[Line, ...]:
    count = int(rng.choice((1, 2, 3), p=(0.7, 0.2, 0.1)))
    family = texts.GOODS if subject.lower() in texts.GOODS else texts.SERVICES
    others = [texts.capitalize(item) for item in family if item != subject.lower()]
    subjects = [subject, *rng.choice(others, count - 1, replace=False).tolist()]
    lines = []
    for number, (label, share) in enumerate(
        zip(subjects, rng.dirichlet([4.0] * count), strict=True), start=1
    ):
        quantity = int(rng.choice(QUANTITIES))
        price = max(100, round(cents * share / quantity))
        lines.append(Line(number, label, quantity, price))
    return tuple(lines)


def _receipts(
    rng: np.random.Generator, order_id: str, issued: date, received: dict[int, int]
) -> tuple[Receipt, ...]:
    """Deliver in one or two times."""
    first = received
    if rng.random() < 0.35:
        first = {number: int(rng.integers(quantity + 1)) for number, quantity in received.items()}
    second = {number: quantity - first[number] for number, quantity in received.items()}
    receipts = []
    for deliveries, latest in ((first, 12), (second, 2)):
        quantities = tuple(
            (number, quantity) for number, quantity in deliveries.items() if quantity
        )
        if quantities:
            day = issued - timedelta(days=latest + int(rng.integers(8)))
            receipt_id = f"GR-{order_id[3:]}-{len(receipts) + 1}"
            receipts.append(Receipt(receipt_id, order_id, day.isoformat(), quantities))
    return tuple(receipts)
