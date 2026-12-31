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
ORDER_SHARE = {"deplacement": 0.60, "depot_garantie": 0.60}
OTHER_ORDER_SHARE = 0.86
RECEIPT_SHARE = {"materiel": 0.72, "prestation": 0.68, "abonnement": 0.50}
OTHER_RECEIPT_SHARE = 0.50
SHORT_RECEIPT_SHARE = 0.15
PARTIAL_SHARE = 0.25
ODD_PRICE_SHARE = 0.28
NEAR_LIMIT_SHARE = 0.12
SMALL_AMOUNT_SHARE = 0.20

LIMITS = (500_00, 5_000_00, 10_000_00)
TOLERANCES = (0, 2, 5)
ADVANCES = (10, 15, 20, 25, 40, 50)  # percent of the order
QUANTITIES = (1, 2, 4, 5, 8, 10, 16, 20, 25, 40)  # divide the limits exactly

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
            created_on=(START - timedelta(days=int(rng.integers(800, 4_000)))).isoformat(),
        )
        for index, name in enumerate(names)
    ]


def make_case(
    seed: int,
    index: int,
    suppliers: list[Supplier],
    new_nature: str | None = None,
    split: texts.Split = "all",
) -> tuple[File, str, int]:
    """Return the file, its nature and the index of its wording."""
    rng = np.random.default_rng([seed, 1, index])
    nature = str(rng.choice(NATURES, p=NATURE_SHARES))
    if new_nature and rng.random() < NEW_NATURE_SHARE:
        nature = new_nature
    supplier = suppliers[rng.integers(len(suppliers))]
    issued = START + timedelta(days=index // INVOICES_PER_DAY)
    text = texts.write(rng, nature, issued.month - 1, f"{rng.integers(1_000, 10_000)}", split)

    ordered, billed = _order_and_invoice(rng, nature, text.item)
    order, receipts = None, ()
    if rng.random() < ORDER_SHARE.get(nature, OTHER_ORDER_SHARE):
        order_id = f"PO-{index + 1:05d}"
        # Some orders are framework orders, much older than the invoice.
        age = rng.integers(200, 700) if rng.random() < 0.3 else rng.integers(25, 120)
        ordered_on = issued - timedelta(days=int(age))
        order = Order(order_id, supplier.supplier_id, ordered_on.isoformat(), ordered)
        received = {} if text.not_started else _received(rng, nature, billed)
        receipts = _receipts(rng, order_id, issued, received)

    account = supplier.iban_last4
    if rng.random() < WRONG_ACCOUNT_SHARE:
        account = f"{(int(account) + int(rng.integers(1, 10_000))) % 10_000:04d}"
    first, *others = billed
    invoice = Invoice(
        invoice_id=f"INV-{index + 1:05d}",
        supplier_id=supplier.supplier_id,
        order_id=order.order_id if order else None,
        issued_on=issued.isoformat(),
        iban_last4=account,
        message=text.message,
        lines=(replace(first, description=text.description), *others),
    )
    return File(invoice, supplier, order, receipts), nature, text.wording


def _order_and_invoice(
    rng: np.random.Generator, nature: str, item: texts.Item
) -> tuple[tuple[Line, ...], tuple[Line, ...]]:
    """Order lines, then invoice lines.

    Natures share the same shapes on purpose: quantities, partial billing and odd prices must not
    tell a delivery from a subscription, an advance or travel costs. Only the text does.
    """
    if nature == "deplacement":
        euros = np.clip(rng.lognormal(np.log(420), 0.95), 60, 9_000)
    elif rng.random() < SMALL_AMOUNT_SHARE:  # as small as travel costs
        euros = np.clip(rng.lognormal(np.log(420), 0.7), 60, 3_000)
    else:
        euros = np.clip(rng.lognormal(np.log(2_200), 1.15), 100, 45_000)

    if nature == "acompte" and rng.random() < 0.6:
        return _advance_in_money(rng, item, euros)
    billed = _lines(rng, nature, item, euros)
    if nature == "acompte":  # billed as a few units of the order
        percent = rng.choice(ADVANCES) if rng.random() < 0.5 else rng.uniform(6, 48)
        return tuple(
            replace(line, quantity=math.ceil(line.quantity * 100 / percent)) for line in billed
        ), billed

    ordered = billed
    if rng.random() < ODD_PRICE_SHARE:
        odd = int(rng.integers(len(billed)))
        billed = tuple(
            replace(line, unit_price=_odd_price(rng, line.unit_price)) if at == odd else line
            for at, line in enumerate(billed)
        )
    if rng.random() < PARTIAL_SHARE:
        ordered = tuple(
            replace(line, quantity=line.quantity + int(rng.integers(1, 3 * line.quantity + 2)))
            for line in ordered
        )
    return ordered, billed


def _advance_in_money(
    rng: np.random.Generator, item: texts.Item, euros: float
) -> tuple[tuple[Line, ...], tuple[Line, ...]]:
    """An advance written as one sum, or spread over the lines at a reduced price."""
    kind = rng.random()
    if kind < 0.35:  # around the 30 % limit
        percent, shift = 30, int(rng.choice((0, 0, -1, 1, 1))) * int(rng.integers(1, 200))
    elif kind < 0.65:
        percent, shift = int(rng.choice(ADVANCES)), 0
    else:
        percent, shift = rng.uniform(6, 48), 0
    ordered = _lines(rng, "acompte", item, euros * 100 / percent)
    if rng.random() < 0.5:
        amount = int(sum(line.quantity * line.unit_price for line in ordered) * percent // 100)
        return ordered, (Line(1, ordered[0].description, 1, amount + shift),)
    return ordered, tuple(
        replace(line, unit_price=int(line.unit_price * percent // 100) + shift) for line in ordered
    )


def _odd_price(rng: np.random.Generator, price: int) -> int:
    """A unit price that differs from the order: often right around a tolerance."""
    kind = rng.random()
    if kind < 0.20:  # a discount, as deep as the reduced price of an advance
        return round(price * rng.uniform(0.25, 0.90))
    if kind < 0.28:
        return round(price * rng.uniform(1.10, 1.50))
    if kind < 0.60:
        return round(price * (1 + rng.uniform(0.003, 0.09)))
    edge = price * (100 + int(rng.choice(TOLERANCES))) // 100
    return edge + int(rng.choice((0, 1, 1, -1))) * int(rng.integers(1, 2 + price // 500))


def _lines(
    rng: np.random.Generator, nature: str, item: texts.Item, euros: float
) -> tuple[Line, ...]:
    """Lines worth about `euros`, at prices that make sense for the items."""
    if rng.random() < NEAR_LIMIT_SHARE:
        line = _near_limit(rng, nature, item)
        if line:
            return (line,)
    count = int(rng.choice((1, 2, 3), p=(0.7, 0.2, 0.1)))
    family = next(f for f in (texts.GOODS, texts.FIELD, texts.DESK) if item in f)
    others = [other for other in family if other != item]
    items = [item, *(others[i] for i in rng.choice(len(others), count - 1, replace=False))]
    lines = []
    for number, share in enumerate(rng.dirichlet([4.0] * count), start=1):
        current = items[number - 1]
        low, high = _price_range(nature, current)
        price = float(np.exp(rng.uniform(np.log(low), np.log(high))))
        quantity = int(np.clip(round(euros * share / price), 1, 60))
        cents = round(price) * 100 if rng.random() < 0.5 else round(price * 100)
        lines.append(Line(number, texts.capitalize(current.label), quantity, cents))
    return tuple(lines)


def _near_limit(rng: np.random.Generator, nature: str, item: texts.Item) -> Line | None:
    """One line whose total is exactly at a visa limit, or a few euros away."""
    limit = int(rng.choice(LIMITS))
    low, high = _price_range(nature, item)
    fitting = [q for q in QUANTITIES if low <= limit / q / 100 <= high]
    if not fitting:
        return None
    quantity = int(rng.choice(fitting))
    shift = int(rng.choice((0, -1, 1))) * int(rng.integers(1, 80))
    return Line(1, texts.capitalize(item.label), quantity, limit // quantity + shift)


def _price_range(nature: str, item: texts.Item) -> tuple[float, float]:
    if nature == "deplacement":
        return 35, 450
    if nature == "abonnement" and item in texts.GOODS:  # renting costs less than buying
        return item.low * 0.25, item.high * 0.5
    return item.low, item.high


def _received(rng: np.random.Generator, nature: str, billed: tuple[Line, ...]) -> dict[int, int]:
    """Quantity recorded by line number. Some teams record receipts where none is expected."""
    if rng.random() >= RECEIPT_SHARE.get(nature, OTHER_RECEIPT_SHARE):
        return {}
    received = {line.number: line.quantity for line in billed}
    if rng.random() < SHORT_RECEIPT_SHARE:
        short = int(rng.integers(1, len(billed) + 1))
        received[short] = int(rng.integers(received[short]))
    return received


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
