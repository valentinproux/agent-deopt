"""Business documents of the fictional company. Amounts are integers, in cents, before tax."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Supplier:
    supplier_id: str
    name: str
    city: str
    status: str  # "active" or "suspended"
    iban_last4: str
    created_on: str


@dataclass(frozen=True)
class Line:
    number: int
    description: str
    quantity: int
    unit_price: int


@dataclass(frozen=True)
class Order:
    order_id: str
    supplier_id: str
    ordered_on: str
    lines: tuple[Line, ...]

    @property
    def total(self) -> int:
        return total(self.lines)


@dataclass(frozen=True)
class Receipt:
    receipt_id: str
    order_id: str
    received_on: str
    quantities: tuple[tuple[int, int], ...]  # (order line number, quantity)


@dataclass(frozen=True)
class Invoice:
    invoice_id: str
    supplier_id: str
    order_id: str | None
    issued_on: str
    iban_last4: str
    message: str
    lines: tuple[Line, ...]

    @property
    def total(self) -> int:
        return total(self.lines)


@dataclass(frozen=True)
class File:
    """Everything the systems know about one invoice."""

    invoice: Invoice
    supplier: Supplier
    order: Order | None
    receipts: tuple[Receipt, ...]


def total(lines: tuple[Line, ...]) -> int:
    return sum(line.quantity * line.unit_price for line in lines)
