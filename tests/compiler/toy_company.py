"""A company small enough to know its rule by heart, and an agent that applies it."""

from __future__ import annotations

import random
from dataclasses import dataclass, replace

from deopt.contracts import Decision, Tool, ToolCall, Trace

NO_ARGUMENTS = {"type": "object", "properties": {}}
TOOLS = tuple(
    Tool(name, "", NO_ARGUMENTS, writes=name == "submit_decision")
    for name in (
        "get_invoice",
        "get_purchase_order",
        "get_receipts",
        "get_supplier",
        "read_policy",
        "submit_decision",
    )
)
LABELS = ("dispute", "routine")
DISPUTES = ("We contest this delivery.", "Part of the order was damaged.")
ROUTINE = ("Thank you for your business.", "Payment within 30 days.", "Best regards.")


@dataclass(frozen=True)
class Company:
    """`disputes` adds a rule that can only be read in the free text of the invoice."""

    seed: int
    disputes: bool = False
    policy: str = "Pay, unless the order, the receipts or the amount say otherwise."
    renamed: tuple[tuple[str, str], ...] = ()
    new_category: str | None = None

    def records(self, case_id: str) -> dict:
        rng = random.Random(f"{self.seed}-{case_id}")
        number = case_id.removeprefix("INV-")
        supplier_id = f"S-{rng.randrange(40):03d}"
        quantity = rng.randint(1, 20)
        ordered = round(min(rng.lognormvariate(8, 1.2), 40_000), 2)
        amount = round(ordered * rng.choice([1, 1, 1, 1, 1.02, 1.04, 1.07, 1.2]), 2)
        received = rng.choice([quantity] * 5 + [rng.randrange(quantity)])
        parts = [received] if rng.random() < 0.6 else [received // 2, received - received // 2]
        has_order = rng.random() < 0.9
        supplier = random.Random(f"{self.seed}-{supplier_id}")
        invoice = {
            "invoice_id": case_id,
            "supplier_id": supplier_id,
            "order_id": f"PO-{number}" if has_order else None,
            "issued_on": f"2026-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}",
            "quantity": quantity,
            "amount": amount,
            "message": rng.choice(DISPUTES if rng.random() < 0.2 else ROUTINE),
        }
        return {
            "get_invoice": invoice,
            "get_purchase_order": {
                "order_id": invoice["order_id"],
                "supplier_id": supplier_id,
                "amount": ordered,
            },
            "get_receipts": {"receipts": [{"quantity": part} for part in parts if part]},
            "get_supplier": {
                "supplier_id": supplier_id,
                "name": f"Supplier {supplier_id}",
                "category": self.new_category or supplier.choice(["goods", "services", "rental"]),
                "blocked": supplier.random() < 0.1,
            },
            "read_policy": {"text": self.policy},
        }

    def truth(self, case_id: str) -> str:
        records = self.records(case_id)
        invoice, order = records["get_invoice"], records["get_purchase_order"]
        if records["get_supplier"]["blocked"]:
            return "hold"
        if self.disputes and invoice["message"] in DISPUTES:
            return "hold"
        if invoice["order_id"] is None:
            return "manager"
        received = sum(receipt["quantity"] for receipt in records["get_receipts"]["receipts"])
        if invoice["amount"] > 1.05 * order["amount"] or received < invoice["quantity"]:
            return "hold"
        return "manager" if invoice["amount"] > 10_000 else "pay"

    def environment(self, case_id: str) -> ToyEnvironment:
        return ToyEnvironment(self, case_id)

    def decide(self, case_id: str) -> Trace:
        """What a careful agent does: read everything, apply the rule."""
        environment = self.environment(case_id)
        calls = []

        def call(name: str, **arguments):
            calls.append(ToolCall(name, arguments, environment.call(name, arguments)))
            return calls[-1].result

        call("read_policy")
        invoice = call("get_invoice", invoice_id=case_id)
        call("get_supplier", supplier_id=invoice["supplier_id"])
        if invoice["order_id"]:
            call("get_purchase_order", order_id=invoice["order_id"])
            call("get_receipts", order_id=invoice["order_id"])
        action = self.truth(case_id)
        call("submit_decision", action=action, reason="rule")
        return Trace(case_id, tuple(calls), Decision(action, "rule"), model="toy")


class ToyEnvironment:
    tools = TOOLS

    def __init__(self, company: Company, case_id: str):
        self.company = company
        self.case_id = case_id
        self.submitted: list[str] = []

    def call(self, name: str, arguments):
        if name == "submit_decision":
            self.submitted.append(arguments["action"])
            return {"status": "recorded"}
        records = self.company.records(self.case_id)
        expected = {
            "get_invoice": {"invoice_id": self.case_id},
            "get_purchase_order": {"order_id": records["get_invoice"]["order_id"]},
            "get_receipts": {"order_id": records["get_invoice"]["order_id"]},
            "get_supplier": {"supplier_id": records["get_invoice"]["supplier_id"]},
            "read_policy": {},
        }
        if arguments != expected[name] or None in arguments.values():
            return {"error": "not found"}
        renamed = dict(self.company.renamed)
        return {renamed.get(f"{name}.{key}", key): v for key, v in records[name].items()}


class KeywordClassifier:
    """Stands for a small model. Counts its calls."""

    def __init__(self):
        self.calls = 0

    def classify(self, text, labels):
        self.calls += 1
        return "dispute" if "contest" in text or "damaged" in text else "routine"


def case_ids(start: int, count: int) -> list[str]:
    return [f"INV-{number:05d}" for number in range(start, start + count)]


def traces(company: Company, count: int) -> list[Trace]:
    return [company.decide(case_id) for case_id in case_ids(0, count)]


def add_noise(clean: list[Trace], company: Company, errors: float, seed: int = 0) -> list[Trace]:
    """What real traces look like: useless, repeated and shuffled calls, and wrong decisions."""
    rng = random.Random(seed)
    noisy = []
    for trace in clean:
        *reads, submit = trace.calls
        invoice = next(call for call in reads if call.name == "get_invoice")
        others = [call for call in reads if call is not invoice]
        rng.shuffle(others)
        reads = [invoice, *others]
        if rng.random() < 0.3:
            reads.append(rng.choice(reads))
        if rng.random() < 0.2:
            wrong = {"supplier_id": trace.case_id}
            result = company.environment(trace.case_id).call("get_supplier", wrong)
            reads.insert(rng.randrange(len(reads)), ToolCall("get_supplier", wrong, result))
        decision = trace.decision
        if rng.random() < errors:
            others = [a for a in ("pay", "hold", "manager") if a != decision.action]
            decision = Decision(rng.choice(others), "mistake")
        noisy.append(replace(trace, calls=(*reads, submit), decision=decision))
    return noisy
