"""Traces of a near-perfect executor on the invoice environment, and ways to score a program."""

from __future__ import annotations

import random
from collections.abc import Collection, Sequence
from typing import get_args

from deopt.compiler import Program, ProgramExecutor, Settings, TextLabel, compile_traces
from deopt.compiler.features import case_fields, text_of
from deopt.contracts import Action, Classifier, Decision, ToolCall, Trace
from deopt.erp.baseline import keyword_nature
from deopt.erp.environment import TOOLS, Company
from deopt.erp.truth import NATURES, Rules

NATURE = TextLabel("nature", ("get_invoice.lines[].description", "get_invoice.message"), NATURES)


def copy_truth(company: Company, case_ids: Sequence[str], errors: float, seed: int) -> list[Trace]:
    """Read everything the case offers, then submit the truth, wrong with probability `errors`."""
    rng = random.Random(seed)
    traces = []
    for case_id in case_ids:
        environment = company.environment(case_id)
        calls = []

        def call(name, _environment=environment, _calls=calls, **arguments):
            _calls.append(ToolCall(name, arguments, _environment.call(name, arguments)))
            return _calls[-1].result

        call("read_policy")
        invoice = call("get_invoice", invoice_id=case_id)
        call("get_supplier", supplier_id=invoice["supplier_id"])
        if invoice["order_id"]:
            call("get_purchase_order", order_id=invoice["order_id"])
            call("get_receipts", order_id=invoice["order_id"])
        decision = company.truth[case_id].decision
        if rng.random() < errors:
            wrong = rng.choice([a for a in get_args(Action) if a != decision.action])
            decision = Decision(wrong, "erreur")
        call("submit_decision", action=decision.action, reason=decision.reason)
        traces.append(Trace(case_id, tuple(calls), decision, model="truth"))
    return traces


class PerfectClassifier:
    """Knows the nature behind each text. An upper bound for any model."""

    def __init__(self, *companies: Company):
        self.natures = {}
        for company, case_id in ((c, case_id) for c in companies for case_id in c.case_ids):
            invoice = company.environment(case_id).call("get_invoice", {"invoice_id": case_id})
            text = text_of(NATURE.fields, case_fields(case_id, {"get_invoice": invoice}))
            self.natures[text] = company.truth[case_id].nature

    def classify(self, text: str, labels: Sequence[str]) -> str:
        return self.natures[text]


class KeywordNature:
    def classify(self, text: str, labels: Sequence[str]) -> str:
        return keyword_nature(text)


def compile_company(
    company: Company,
    case_ids: Sequence[str],
    classifier: Classifier | None,
    seed: int = 0,
    settings: Settings | None = None,
) -> Program:
    traces = copy_truth(company, case_ids, errors=0.01, seed=seed)
    return compile_traces(traces, TOOLS, [NATURE] if classifier else [], classifier, settings)


def judge(
    program: Program, company: Company, case_ids: Sequence[str], classifier: Classifier | None
) -> dict[str, bool | None]:
    """Is each decision right? None when the program hands the case to the agent."""
    executor = ProgramExecutor(program, classifier)
    verdicts = {}
    for case_id in case_ids:
        decision = executor.run(case_id, company.environment(case_id)).decision
        truth = company.truth[case_id].decision.action
        verdicts[case_id] = None if decision is None else decision.action == truth
    return verdicts


def score(verdicts: Collection[bool | None]) -> tuple[float, float]:
    """Accuracy among decided cases, and share of cases handed to the agent."""
    decided = [v for v in verdicts if v is not None]
    return sum(decided) / max(1, len(decided)), 1 - len(decided) / len(verdicts)


def near_limit(company: Company, case_id: str) -> bool:
    """Is the case close to a limit that applies to its nature: 20 euros, or half a point?"""
    rules, file, nature = Rules(), company.files[case_id], company.truth[case_id].nature
    invoice, order = file.invoice, file.order
    limits = {"prestation": rules.services_above, "deplacement": rules.travel_above}
    if abs(invoice.total - limits.get(nature, rules.manager_above)) <= 20_00:
        return True
    if order is None or nature == "deplacement":
        return False
    if nature == "acompte":
        return abs(100 * invoice.total / order.total - rules.advance_percent) <= 0.5
    tolerance = {
        "materiel": rules.goods_tolerance,
        "prestation": rules.services_tolerance,
        "abonnement": rules.subscription_tolerance,
    }[nature]
    ordered = {line.number: line.unit_price for line in order.lines}
    excess = [100 * (line.unit_price / ordered[line.number] - 1) for line in invoice.lines]
    # An unchanged price is the ordinary case, even where no excess is allowed.
    return any(e != 0 and abs(e - tolerance) <= 0.5 for e in excess)
