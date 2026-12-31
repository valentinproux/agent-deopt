"""Which tools to call, and where each argument comes from, inferred from traces."""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from graphlib import CycleError, TopologicalSorter
from typing import Literal

from deopt.compiler.features import CASE_ID, leaves, same, type_name
from deopt.contracts import Json, ToolCall, Trace

SUBMIT = "submit_decision"


class CompilationError(ValueError):
    """The traces do not support a program. The message says which evidence is missing."""


@dataclass(frozen=True)
class Binding:
    """Origin of one argument, with its evidence: `support` traces out of `seen`.

    `rivals` explain the traces exactly as well. The program picks one source and makes their
    equality an assumption, so a case that would tell them apart goes back to the agent.
    """

    argument: str
    origin: Literal["case_id", "field", "constant"]
    value: Json
    support: int
    seen: int
    rivals: tuple[str, ...] = ()

    def resolve(self, scalars: Mapping[str, Json]) -> Json:
        return self.value if self.origin == "constant" else scalars.get(self.value)


@dataclass(frozen=True)
class Step:
    tool: str
    bindings: tuple[Binding, ...]
    seen: int

    def arguments(self, scalars: Mapping[str, Json]) -> dict[str, Json] | None:
        """None when a bound value is absent: an invoice without an order has none to fetch."""
        values = {b.argument: b.resolve(scalars) for b in self.bindings}
        return None if any(v is None for v in values.values()) else values


def scalars_of(case_id: str, results: Mapping[str, Json]) -> dict[str, Json]:
    """Values an argument may come from. Lists are left out: which item was meant is a guess."""
    found: dict[str, Json] = {CASE_ID: case_id}
    for tool, result in results.items():
        found.update((n, v) for n, v in leaves(tool, result) if type_name(v) != "list")
    return found


def infer_plan(
    traces: Sequence[Trace], documents: Collection[str], min_share: float, rare: float
) -> tuple[Step, ...]:
    """Steps in execution order, without the tools used in less than a share `rare` of the traces.

    A tool used now and then is kept: the agent may only need it for some of the decisions.
    """
    seen = Counter(tool for t in traces for tool in {c.name for c in t.calls} - {SUBMIT})
    tools = [t for t, n in seen.items() if n > rare * len(traces) or t in documents]
    rank = _usual_order(traces, tools)
    steps = {tool: _infer_step(tool, traces, rank, min_share) for tool in tools}
    sources = {
        tool: {b.value.partition(".")[0] for b in step.bindings if b.origin == "field"}
        for tool, step in steps.items()
    }
    try:
        order = list(TopologicalSorter(dict(sorted(sources.items()))).static_order())
    except CycleError as error:
        raise CompilationError(f"circular arguments between tools: {error.args[1]}") from error
    # Documents first: if the rules changed, nothing else is worth reading.
    order.sort(key=lambda tool: tool not in documents or bool(sources[tool]))
    return tuple(steps[tool] for tool in order)


def replay(trace: Trace, plan: Sequence[Step]) -> tuple[dict[str, Json], list[str]]:
    """Results the plan would have read in this trace, and the tools the agent skipped."""
    results: dict[str, Json] = {}
    skipped = []
    for step in plan:
        arguments = step.arguments(scalars_of(trace.case_id, results))
        if arguments is None:
            continue
        call = find_call(trace, step.tool, arguments)
        if call is None:
            skipped.append(step.tool)
        else:
            results[step.tool] = call.result
    return results, skipped


def find_call(trace: Trace, tool: str, arguments: Mapping[str, Json]) -> ToolCall | None:
    matches = (c for c in trace.calls if c.name == tool and _same_arguments(c.arguments, arguments))
    return next(matches, None)


def _same_arguments(left: Mapping[str, Json], right: Mapping[str, Json]) -> bool:
    return left.keys() == right.keys() and all(same(left[k], right[k]) for k in left)


def _usual_order(traces: Sequence[Trace], tools: Collection[str]) -> dict[str, int]:
    """Rank of each tool by average first position, used only to break ties between sources."""
    positions: dict[str, list[int]] = {tool: [] for tool in tools}
    for trace in traces:
        names = [call.name for call in trace.calls]
        for tool in set(names) & positions.keys():
            positions[tool].append(names.index(tool))
    ordered = sorted(tools, key=lambda t: (sum(positions[t]) / max(1, len(positions[t])), t))
    return {tool: i for i, tool in enumerate(ordered)}


def _infer_step(
    tool: str, traces: Sequence[Trace], rank: Mapping[str, int], min_share: float
) -> Step:
    # Per trace: the arguments of each call, with what the agent had already read by then.
    cases: list[list[tuple[Mapping[str, Json], dict[str, list[Json]]]]] = []
    for trace in traces:
        visible: dict[str, list[Json]] = {CASE_ID: [trace.case_id]}
        calls = []
        for call in trace.calls:
            if call.name == tool and None not in call.arguments.values():
                calls.append((call.arguments, {n: list(v) for n, v in visible.items()}))
            elif call.name in rank and call.name != tool:
                for name, value in leaves(call.name, call.result):
                    if type_name(value) not in ("null", "list"):
                        visible.setdefault(name, []).append(value)
        if calls:
            cases.append(calls)
    names = Counter(name for calls in cases for arguments, _ in calls for name in arguments)
    total = sum(len(calls) for calls in cases)
    bindings = tuple(
        _infer_binding(tool, name, cases, rank, min_share)
        for name, count in sorted(names.items())
        if 2 * count >= total
    )
    return Step(tool, bindings, len(cases))


def _infer_binding(tool, argument, cases, rank, min_share) -> Binding:
    support: Counter[str] = Counter()
    constants: Counter[str] = Counter()
    for calls in cases:
        explained, literals = set(), set()
        for arguments, visible in calls:
            if argument not in arguments:
                continue
            wanted = arguments[argument]
            literals.add(json.dumps(wanted, sort_keys=True))
            explained |= {
                n for n, values in visible.items() if any(same(v, wanted) for v in values)
            }
        support.update(explained)
        constants.update(literals)

    best = max([*support.values(), *constants.values()], default=0)
    if best < min_share * len(cases):
        clues = ", ".join(f"{n} ({k}/{len(cases)})" for n, k in support.most_common(3))
        raise CompilationError(
            f"{tool}: no single origin explains argument '{argument}'. Best: {clues or 'none'}"
        )

    def usual(name: str) -> tuple[int, str]:
        return (-1, name) if name == CASE_ID else (rank[name.partition(".")[0]], name)

    tied = sorted((n for n, k in support.items() if k == best), key=usual)
    literal, count = constants.most_common(1)[0]
    if count == best:
        # Only one value was ever seen: that is all the traces prove, whatever field equals it.
        return Binding(argument, "constant", json.loads(literal), best, len(cases), tuple(tied))
    origin = "case_id" if tied[0] == CASE_ID else "field"
    return Binding(argument, origin, tied[0], best, len(cases), tuple(tied[1:]))
