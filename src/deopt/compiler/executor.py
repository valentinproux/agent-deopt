"""Run a compiled program, and stop before deciding when one of its assumptions breaks."""

from __future__ import annotations

from dataclasses import dataclass

from deopt.compiler.features import case_fields, label, text_of
from deopt.compiler.plan import SUBMIT, scalars_of
from deopt.compiler.program import Broken, Program
from deopt.compiler.rules import Rule
from deopt.contracts import Classifier, Decision, Environment, Json, ToolCall, Trace, Usage


@dataclass(frozen=True)
class Outcome:
    """A trace, with the rule that decided or the assumptions that stopped the program."""

    trace: Trace
    rule: Rule | None = None
    broken: tuple[Broken, ...] = ()


class ProgramExecutor:
    """An `Executor` that never submits when in doubt: the decision is then None."""

    def __init__(self, program: Program, classifier: Classifier | None = None):
        if program.texts and classifier is None:
            raise ValueError("this program labels texts and needs a classifier")
        self.program = program
        self.classifier = classifier

    def run(self, case_id: str, environment: Environment) -> Trace:
        return self.attempt(case_id, environment).trace

    def attempt(self, case_id: str, environment: Environment) -> Outcome:
        """Same as `run`, and says why."""
        program = self.program
        calls: list[ToolCall] = []
        results: dict[str, Json] = {}
        labels: dict[str, str] = {}

        def stop(broken: list[Broken], rule: Rule | None = None) -> Outcome:
            usage = Usage(model_calls=len(labels))
            return Outcome(
                Trace(case_id, tuple(calls), None, usage, "compiled"), rule, tuple(broken)
            )

        available = {tool.name for tool in environment.tools}
        absent = [s.tool for s in program.plan if s.tool not in available]
        if absent:
            return stop([Broken("tool", name, "no longer offered") for name in absent])
        for step in program.plan:
            arguments = step.arguments(scalars_of(case_id, results))
            if arguments is None:
                continue
            result = environment.call(step.tool, arguments)
            calls.append(ToolCall(step.tool, arguments, result))
            results[step.tool] = result
            if broken := program.broken_assumptions(case_id, results):
                return stop(broken)

        # The classifier comes last: a case that is already refused costs nothing.
        fields = case_fields(case_id, results)
        for text in program.texts:
            if value := text_of(text.fields, fields):
                labels[text.name] = self.classifier.classify(value, text.labels)
                fields[label(text.name)] = labels[text.name]
        if labels and (broken := program.broken_assumptions(case_id, results, labels)):
            return stop(broken)

        rule = program.decide(fields)
        if rule.action is None:
            return stop([Broken("rule", str(rule), f"traces agree at {rule.agreement:.0%}")], rule)
        decision = Decision(rule.action, f"compiled rule: {rule}")
        arguments = {"action": decision.action, "reason": decision.reason}
        calls.append(ToolCall(SUBMIT, arguments, environment.call(SUBMIT, arguments)))
        usage = Usage(model_calls=len(labels))
        return Outcome(Trace(case_id, tuple(calls), decision, usage, "compiled"), rule)
