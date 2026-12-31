"""Traces of a near-perfect executor on the invoice environment, and ways to score a program."""

from __future__ import annotations

import random
from collections.abc import Sequence
from typing import get_args

from deopt.compiler import Program, ProgramExecutor, Settings, TextLabel, compile_traces
from deopt.compiler.features import case_fields, text_of
from deopt.contracts import Action, Classifier, Decision, ToolCall, Trace
from deopt.erp.baseline import keyword_nature
from deopt.erp.environment import TOOLS, Company
from deopt.erp.truth import NATURES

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

    def __init__(self, company: Company):
        self.natures = {}
        for case_id in company.case_ids:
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


def score(
    program: Program, company: Company, case_ids: Sequence[str], classifier: Classifier | None
) -> tuple[float, float]:
    """Accuracy among decided cases, and share of cases handed to the agent."""
    executor = ProgramExecutor(program, classifier)
    decisions = [(c, executor.run(c, company.environment(c)).decision) for c in case_ids]
    decided = [(c, d) for c, d in decisions if d is not None]
    right = sum(d.action == company.truth[c].decision.action for c, d in decided)
    return right / max(1, len(decided)), 1 - len(decided) / len(case_ids)
