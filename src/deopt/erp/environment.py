"""The systems an agent can query, on top of SQLite, and the entry point `load`."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import get_args

from deopt.contracts import Action, Decision, Json, Tool
from deopt.erp import policy
from deopt.erp.changes import CHANGES, View
from deopt.erp.generator import make_case, make_suppliers
from deopt.erp.records import File, Line, Supplier
from deopt.erp.texts import Split
from deopt.erp.truth import Rules, Verdict, judge

# Results name the version they were measured on. Change it with any change of the outputs.
ERP_VERSION = "3"
VAT_PERCENT = 20

_SCHEMA = """
CREATE TABLE suppliers (id TEXT PRIMARY KEY, name, city, status, iban_last4, created_on);
CREATE TABLE invoices (id TEXT PRIMARY KEY, supplier_id, order_id, issued_on, iban_last4, message);
CREATE TABLE invoice_lines (invoice_id, number, description, quantity, unit_price);
CREATE TABLE orders (id TEXT PRIMARY KEY, supplier_id, ordered_on);
CREATE TABLE order_lines (order_id, number, description, quantity, unit_price);
CREATE TABLE receipts (id TEXT PRIMARY KEY, order_id, received_on);
CREATE TABLE receipt_lines (receipt_id, number, quantity);
CREATE INDEX invoice_lines_by_invoice ON invoice_lines (invoice_id);
CREATE INDEX order_lines_by_order ON order_lines (order_id);
CREATE INDEX receipts_by_order ON receipts (order_id);
CREATE INDEX receipt_lines_by_receipt ON receipt_lines (receipt_id);
"""


def _tool(
    name: str, description: str, properties: Mapping[str, Json], writes: bool = False
) -> Tool:
    schema = {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }
    return Tool(name, description, schema, writes)


def _text(description: str) -> dict[str, Json]:
    return {"type": "string", "description": description}


TOOLS = (
    _tool(
        "get_invoice",
        "Lit une facture : lignes, montants en euros, message du fournisseur, numéro de commande.",
        {"invoice_id": _text("Identifiant de la facture, par exemple INV-00012.")},
    ),
    _tool(
        "get_purchase_order",
        "Lit une commande et ses lignes : quantités commandées et prix unitaires en euros.",
        {"order_id": _text("Identifiant de la commande, par exemple PO-00012.")},
    ),
    _tool(
        "get_receipts",
        "Liste toutes les réceptions d'une commande. La liste est vide si rien n'a été reçu.",
        {"order_id": _text("Identifiant de la commande, par exemple PO-00012.")},
    ),
    _tool(
        "get_supplier",
        "Lit la fiche d'un fournisseur : statut et fin du compte bancaire connu.",
        {"supplier_id": _text("Identifiant du fournisseur, par exemple S-012.")},
    ),
    _tool("read_policy", "Lit le document de règles en vigueur pour le contrôle des factures.", {}),
    _tool(
        "submit_decision",
        "Enregistre la décision sur la facture en cours et clôt le dossier.",
        {
            "action": {
                "type": "string",
                "enum": list(get_args(Action)),
                "description": "pay : payer, hold : bloquer, manager : visa d'un responsable.",
            },
            "reason": _text("Justification en une phrase."),
        },
        writes=True,
    ),
)


class InvoiceEnvironment:
    """The company's systems on the day one invoice is handled. Implements `Environment`."""

    tools = TOOLS

    def __init__(self, database: sqlite3.Connection, invoice_id: str, view: View) -> None:
        self.invoice_id = invoice_id
        self.decision: Decision | None = None
        self._database = database
        self._view = view

    def call(self, name: str, arguments: Mapping[str, Json]) -> Json:
        """Run a tool. Mistakes of the caller come back as `{"error": ...}`, never raised."""
        tool = next((tool for tool in TOOLS if tool.name == name), None)
        if tool is None:
            return {"error": f"outil inconnu : {name}", "tools": [tool.name for tool in TOOLS]}
        problem = _check(tool, arguments)
        if problem:
            return {"error": problem}
        return getattr(self, f"_{name}")(**arguments)

    def _get_invoice(self, invoice_id: str) -> Json:
        row = self._row("SELECT * FROM invoices WHERE id = ?", invoice_id)
        if row is None:
            return {"error": f"facture introuvable : {invoice_id}"}
        lines = self._lines("invoice_lines", "invoice_id", invoice_id)
        cents = sum(line["quantity"] * line["unit_price"] for line in lines)
        vat = round(cents * VAT_PERCENT / 100)
        invoice = {
            "invoice_id": invoice_id,
            "supplier_id": row["supplier_id"],
            "order_id": row["order_id"],
            "issued_on": row["issued_on"],
            "iban_last4": row["iban_last4"],
            "lines": [_priced(line) for line in lines],
            "total_excl_tax": cents / 100,
            "vat": vat / 100,
            "total_incl_tax": (cents + vat) / 100,
            "message": row["message"],
        }
        renamed = {self._view.renamed.get(key, key): value for key, value in invoice.items()}
        return renamed | dict(self._view.added)

    def _get_purchase_order(self, order_id: str) -> Json:
        row = self._row("SELECT * FROM orders WHERE id = ?", order_id)
        if row is None:
            return {"error": f"commande introuvable : {order_id}"}
        lines = self._lines("order_lines", "order_id", order_id)
        return {
            "order_id": order_id,
            "supplier_id": row["supplier_id"],
            "ordered_on": row["ordered_on"],
            "lines": [_priced(line) for line in lines],
            "total_excl_tax": sum(line["quantity"] * line["unit_price"] for line in lines) / 100,
        }

    def _get_receipts(self, order_id: str) -> Json:
        if self._row("SELECT id FROM orders WHERE id = ?", order_id) is None:
            return {"error": f"commande introuvable : {order_id}"}
        receipts = self._database.execute(
            "SELECT * FROM receipts WHERE order_id = ? ORDER BY id", (order_id,)
        ).fetchall()
        return {
            "order_id": order_id,
            "receipts": [
                {
                    "receipt_id": receipt["id"],
                    "received_on": receipt["received_on"],
                    "lines": [
                        {"line": line["number"], "quantity": line["quantity"]}
                        for line in self._lines("receipt_lines", "receipt_id", receipt["id"])
                    ],
                }
                for receipt in receipts
            ],
        }

    def _get_supplier(self, supplier_id: str) -> Json:
        row = self._row("SELECT * FROM suppliers WHERE id = ?", supplier_id)
        if row is None:
            return {"error": f"fournisseur introuvable : {supplier_id}"}
        supplier = dict(row)
        return {"supplier_id": supplier.pop("id"), **supplier}

    def _read_policy(self) -> Json:
        return {"title": policy.TITLE, "text": self._view.policy}

    def _submit_decision(self, action: Action, reason: str) -> Json:
        if self.decision is not None:
            return {"error": "une décision est déjà enregistrée pour cette facture"}
        self.decision = Decision(action, reason)
        return {"status": "recorded", "invoice_id": self.invoice_id, "action": action}

    def _row(self, query: str, key: str) -> sqlite3.Row | None:
        return self._database.execute(query, (key,)).fetchone()

    def _lines(self, table: str, column: str, key: str) -> list[sqlite3.Row]:
        # `table` and `column` are constants of this module, never values from the caller.
        query = f"SELECT * FROM {table} WHERE {column} = ? ORDER BY number"
        return self._database.execute(query, (key,)).fetchall()


@dataclass(frozen=True)
class Company:
    """A stream of invoices to handle in order.

    `truth` and `files` are for scoring: pass only what `environment` returns to an agent.
    """

    case_ids: tuple[str, ...]
    truth: Mapping[str, Verdict]
    files: Mapping[str, File]
    wordings: Mapping[str, int]
    changed_at: int
    _database: sqlite3.Connection
    _before: View
    _after: View

    def environment(self, case_id: str) -> InvoiceEnvironment:
        """A fresh environment for one invoice, as the systems look on that day."""
        changed = self.case_ids.index(case_id) >= self.changed_at
        return InvoiceEnvironment(self._database, case_id, self._after if changed else self._before)


def load(
    seed: int,
    n: int,
    change: str | None = None,
    at: int | None = None,
    wordings: Split = "all",
) -> Company:
    """Build `n` invoices. From the invoice of index `at` on, `change` is in force.

    `change` is a key of `CHANGES`; `at` defaults to the middle of the stream. Invoices do not
    depend on `n`, and are the same with and without a change unless it brings a new nature.
    `wordings` keeps the "train" or the "test" phrasings only: no sentence of a supplier about its
    expense belongs to both.
    """
    if wordings not in get_args(Split):
        raise ValueError(f"unknown wordings: {wordings}, expected one of {get_args(Split)}")
    if change is not None and change not in CHANGES:
        raise ValueError(f"unknown change: {change}, expected one of {', '.join(CHANGES)}")
    if change is None and at is not None:
        raise ValueError("`at` needs a `change`")
    changed_at = n if change is None else n // 2 if at is None else at
    after = CHANGES[change] if change else None

    suppliers = make_suppliers(seed)
    truth, files, indices = {}, {}, {}
    for index in range(n):
        current = after if index >= changed_at else None
        file, nature, wording = make_case(
            seed, index, suppliers, current.new_nature if current else None, wordings
        )
        case_id = file.invoice.invoice_id
        files[case_id] = file
        indices[case_id] = wording
        truth[case_id] = judge(file, nature, current.rules if current else Rules())
    return Company(
        case_ids=tuple(files),
        truth=truth,
        files=files,
        wordings=indices,
        changed_at=changed_at,
        _database=_store(suppliers, files.values()),
        _before=View(),
        _after=after.view if after else View(),
    )


def _store(suppliers: Iterable[Supplier], files: Iterable[File]) -> sqlite3.Connection:
    # The database is read-only once filled, so an API may query it from several threads.
    database = sqlite3.connect(":memory:", check_same_thread=False)
    database.row_factory = sqlite3.Row
    database.executescript(_SCHEMA)

    def insert(table: str, *values: Json) -> None:
        marks = ", ".join("?" * len(values))
        database.execute(f"INSERT INTO {table} VALUES ({marks})", values)

    def insert_lines(table: str, key: str, lines: Iterable[Line]) -> None:
        for line in lines:
            insert(table, key, line.number, line.description, line.quantity, line.unit_price)

    for s in suppliers:
        insert("suppliers", s.supplier_id, s.name, s.city, s.status, s.iban_last4, s.created_on)
    for file in files:
        i, order = file.invoice, file.order
        insert(
            "invoices",
            *(i.invoice_id, i.supplier_id, i.order_id, i.issued_on, i.iban_last4, i.message),
        )
        insert_lines("invoice_lines", i.invoice_id, i.lines)
        if order:
            insert("orders", order.order_id, order.supplier_id, order.ordered_on)
            insert_lines("order_lines", order.order_id, order.lines)
        for receipt in file.receipts:
            insert("receipts", receipt.receipt_id, receipt.order_id, receipt.received_on)
            for number, quantity in receipt.quantities:
                insert("receipt_lines", receipt.receipt_id, number, quantity)
    database.commit()
    database.execute("PRAGMA query_only = ON")
    return database


def _priced(line: sqlite3.Row) -> dict[str, Json]:
    return {
        "line": line["number"],
        "description": line["description"],
        "quantity": line["quantity"],
        "unit_price": line["unit_price"] / 100,
        "amount": line["quantity"] * line["unit_price"] / 100,
    }


def _check(tool: Tool, arguments: Json) -> str | None:
    """Validate against the schema. Every parameter of these tools is a required string."""
    if not isinstance(arguments, Mapping):
        return "les arguments doivent être un objet JSON"
    properties = tool.parameters["properties"]
    if set(arguments) != set(properties):
        expected = ", ".join(properties) or "aucun"
        return f"arguments attendus par {tool.name} : {expected}"
    for name, value in arguments.items():
        if not isinstance(value, str) or not value.strip():
            return f"{name} doit être un texte non vide"
        allowed = properties[name].get("enum")
        if allowed and value not in allowed:
            return f"{name} doit valoir l'une de ces valeurs : {', '.join(allowed)}"
    return None
