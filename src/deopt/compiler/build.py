"""Compile traces into a program. No model is called, except the classifier you inject."""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, replace
from itertools import combinations, permutations
from statistics import median

from deopt.compiler.features import (
    CASE_ID,
    case_fields,
    feature_value,
    label,
    rows_of,
    same,
    schema,
    text_of,
    type_name,
)
from deopt.compiler.plan import CompilationError, Step, find_call, infer_plan, replay, scalars_of
from deopt.compiler.program import Assumptions, Program, TextLabel, fingerprint
from deopt.compiler.rules import learn_rules
from deopt.contracts import Classifier, Environment, Json, Tool, ToolCall, Trace

Fields = Mapping[str, Json]

# Beyond this many values a text is prose or a name. Rules on it would be learned by heart.
MAX_CATEGORIES = 50


@dataclass(frozen=True)
class Settings:
    """`min_support` is the number of examples below which nothing is considered known."""

    documents: tuple[str, ...] = ("read_policy",)
    ignored: tuple[str, ...] = ()
    min_support: int = 5
    min_share: float = 0.95
    min_agreement: float = 0.8
    max_incomplete: float = 0.1
    cited_thresholds: bool = True


def compile_traces(
    traces: Sequence[Trace],
    tools: Sequence[Tool],
    texts: Sequence[TextLabel] = (),
    classifier: Classifier | None = None,
    settings: Settings | None = None,
) -> Program:
    """Raise `CompilationError` when the traces do not justify a program."""
    settings = settings or Settings()
    decided = [t for t in traces if t.decision is not None]
    if len(decided) < 2 * settings.min_support:
        raise CompilationError(f"{len(decided)} decided traces are not enough")
    plan = _read_only_plan(decided, tools, settings)
    documents = _documents(decided, plan, settings.documents)
    kept, results = _complete(decided, plan, settings)
    cases = [case_fields(t.case_id, r) for t, r in zip(kept, results, strict=True)]
    _label_texts(cases, texts, classifier)

    hidden = {*settings.ignored, *(field for t in texts for field in t.fields)}
    assumptions, numeric, categories = _study(cases, results, plan, documents, hidden, settings)
    actions = [t.decision.action for t in kept]
    cited = []
    if settings.cited_thresholds:
        read = _reads(decided, settings.documents)
        cited = cited_numbers(json.dumps(read, ensure_ascii=False))
    rules = learn_rules(
        cases,
        actions,
        numeric,
        categories,
        settings.min_support,
        settings.min_agreement,
        cited,
    )
    used = {c.feature for rule in rules for c in rule.when}
    useless = {label(t.name) for t in texts} - used
    return Program(
        plan=plan,
        texts=tuple(t for t in texts if label(t.name) in used),
        rules=rules,
        assumptions=replace(
            assumptions,
            categories={k: v for k, v in assumptions.categories.items() if k not in useless},
        ),
        evidence={
            "traces": len(traces),
            "undecided": len(traces) - len(decided),
            "incomplete": len(decided) - len(kept),
            "learned_from": len(kept),
        },
    )


def complete_traces(
    traces: Sequence[Trace],
    tools: Sequence[Tool],
    environment: Environment,
    settings: Settings | None = None,
) -> list[Trace]:
    """Redo the reads an agent skipped because it could already decide.

    Without them the program would learn only from the cases the agent looked at in full.
    Valid only while the records are still those the agent saw.
    """
    settings = settings or Settings()
    plan = _read_only_plan([t for t in traces if t.decision is not None], tools, settings)
    completed = []
    for trace in traces:
        results: dict[str, Json] = {}
        added = []
        for step in plan:
            arguments = step.arguments(scalars_of(trace.case_id, results))
            if arguments is None:
                continue
            call = find_call(trace, step.tool, arguments)
            if call is None:
                call = ToolCall(step.tool, arguments, environment.call(step.tool, arguments))
                added.append(call)
            results[step.tool] = call.result
        completed.append(replace(trace, calls=(*trace.calls, *added)))
    return completed


def _read_only_plan(
    traces: Sequence[Trace], tools: Sequence[Tool], settings: Settings
) -> tuple[Step, ...]:
    plan = infer_plan(traces, settings.documents, settings.min_share, settings.max_incomplete)
    readable = {tool.name for tool in tools if not tool.writes}
    refused = [step.tool for step in plan if step.tool not in readable]
    if refused:
        raise CompilationError(f"not declared as read-only tools: {refused}")
    return plan


def _documents(
    traces: Sequence[Trace], plan: Sequence[Step], names: Collection[str]
) -> dict[str, str]:
    documents = {}
    for name in names:
        if name not in {step.tool for step in plan}:
            raise CompilationError(f"{name} never read: a change of the rules would go unseen")
        versions = {fingerprint(c.result) for t in traces for c in t.calls if c.name == name}
        if len(versions) > 1:
            raise CompilationError(f"traces mix {len(versions)} versions of {name}")
        documents[name] = versions.pop()
    return documents


def _reads(traces: Sequence[Trace], names: Collection[str]) -> list[Json]:
    """One copy of each document: all traces carry the same one."""
    results = {c.name: c.result for t in traces for c in t.calls if c.name in names}
    return [results[name] for name in names]


def cited_numbers(text: str) -> list[float]:
    """Numbers of a document, with the ratios a percentage can stand for: 2 % is 0.02 or 1.02."""
    numbers = {1.0}
    for digits, percent in re.findall(r"(\d+(?:[ \u00a0\u202f]\d{3})*(?:[.,]\d+)?)\s*(%?)", text):
        value = float(re.sub(r"\s", "", digits).replace(",", "."))
        numbers |= {value / 100, round(1 + value / 100, 6)} if percent else {value}
    return sorted(numbers)


def _complete(
    traces: Sequence[Trace], plan: Sequence[Step], settings: Settings
) -> tuple[list[Trace], list[dict[str, Json]]]:
    """Traces that contain every read of the plan, with those results, documents aside."""
    steps = [step for step in plan if step.tool not in settings.documents]
    kept, results = [], []
    missing: Counter[tuple[str, str]] = Counter()
    for trace in traces:
        found, skipped = replay(trace, steps)
        if skipped:
            missing[skipped[0], trace.decision.action] += 1
        else:
            kept.append(trace)
            results.append(found)
    if len(traces) - len(kept) > settings.max_incomplete * len(traces):
        # Those cases are not random: the agent often stops reading once it can decide.
        clues = ", ".join(f"{t} before '{a}' ({n})" for (t, a), n in missing.most_common(3))
        raise CompilationError(f"reads skipped in too many traces: {clues}. See complete_traces")
    return kept, results


def _label_texts(
    cases: Sequence[dict[str, Json]], texts: Sequence[TextLabel], classifier: Classifier | None
) -> None:
    if texts and classifier is None:
        raise CompilationError("text labels need a classifier")
    for text in texts:
        known: dict[str, str] = {}
        for fields in cases:
            value = text_of(text.fields, fields)
            if value:
                if value not in known:
                    known[value] = classifier.classify(value, text.labels)
                fields[label(text.name)] = known[value]


def _study(
    cases: Sequence[Fields],
    results: Sequence[Mapping[str, Json]],
    plan: Sequence[Step],
    documents: Mapping[str, str],
    hidden: Collection[str],
    settings: Settings,
) -> tuple[Assumptions, list[str], dict[str, tuple[Json, ...]]]:
    """What the traces show of each field: the assumptions, and the features to learn from."""
    enough = settings.min_support
    shapes, types = _shapes(results, enough)
    kinds: dict[str, set[str]] = {}
    for fields in cases:
        for name, value in fields.items():
            kinds.setdefault(name, set()).add(type_name(value))
    visible = [n for n in kinds if n not in hidden]

    always, sometimes = _equalities(cases, [n for n in visible if "string" in kinds[n]], enough)
    sources = {b.value for step in plan for b in step.bindings if b.origin != "constant"}
    sources |= {rival for step in plan for b in step.bindings for rival in b.rivals}
    identifiers = _aliases(cases, sources, kinds)
    # What is compared with an identifier is one too: the account on an invoice, for instance.
    identifiers |= {n for pair in (*always, *sometimes) if identifiers & {*pair} for n in pair}

    tables, joins = _tables(cases, [n for n in visible if "list" in kinds[n]])
    keys = {f"{table}[].{key}" for _, table, key in joins}
    numbers = [n for n in visible if kinds[n] - {"null"} == {"number"} and n not in identifiers]
    numbers += [f"count({table})" for table in tables]
    columns = [f"{table}[].{key}" for table, found in tables.items() for key in found]
    numbers += [f"sum({c})" for c in columns if c not in keys and c not in hidden]
    ranges = {}
    for name in numbers:
        values = [v for f in cases if (v := feature_value(name, f)) is not None]
        margin = (max(values) - min(values)) / 2
        ranges[name] = (min(values) - margin, max(values) + margin)

    categories: dict[str, tuple[Json, ...]] = {}
    for name in visible:
        if name in identifiers or not kinds[name] & {"string", "boolean"}:
            continue
        counts = Counter(f[name] for f in cases if f.get(name) is not None)
        if len(counts) > MAX_CATEGORIES or all(_is_date(value) for value in counts):
            continue
        if "boolean" in kinds[name] or len(counts) * enough <= counts.total():
            categories[name] = tuple(sorted(v for v, n in counts.items() if n >= enough))

    assumptions = Assumptions(documents, shapes, types, categories, ranges, always)
    by_line = [
        f"{side}({left}[].{field}, {right}[].{field}, {key})"
        for side in ("highest", "lowest")
        for left, right, key in joins
        for field in tables[left]
        if field in tables[right] and field != key
    ]
    distinct = _without_multiples(cases, numbers)
    features = [*distinct, *by_line, *_comparable(cases, distinct)]
    flags = {f"equal({left}, {right})": (True, False) for left, right in sometimes}
    return assumptions, features, {**categories, **flags}


def _is_date(value: Json) -> bool:
    """A date is always new sooner or later, so it is not a category."""
    return isinstance(value, str) and re.match(r"\d{4}-\d\d-\d\d", value) is not None


def _tables(
    cases: Sequence[Fields], paths: Sequence[str]
) -> tuple[dict[str, list[str]], list[tuple[str, str, str]]]:
    """Numeric columns of each list, and the pairs of lists that describe the same items."""
    rows = {path: [rows_of(path, f) for f in cases] for path in paths}
    tables = {}
    for path, lists in rows.items():
        values: dict[str, set[str]] = {}
        for row in (row for found in lists for row in found or ()):
            for key, value in row.items():
                values.setdefault(key, set()).add(type_name(value))
        tables[path] = [key for key, kinds in values.items() if kinds == {"number"}]
    joins = []
    for left, right in permutations(paths, 2):
        both = [(a, b) for a, b in zip(rows[left], rows[right], strict=True) if a and b]
        shared = [k for k in tables[left] if k in tables[right]]
        shares = {key: _match_share(both, key) for key in shared}
        key = max(shares, key=shares.get, default=None)
        if key and shares[key] >= 0.9:
            joins.append((left, right, key))
    return tables, joins


def _match_share(pairs: Sequence[tuple[list, list]], key: str) -> float:
    """Share of the right items found on the left, or 0 if `key` does not identify them."""
    matched = total = 0
    for left, right in pairs:
        wanted = [row[key] for row in right]
        if len(set(wanted)) < len(wanted):
            return 0.0
        matched += len(set(wanted) & {row[key] for row in left})
        total += len(wanted)
    return matched / total if total else 0.0


def _shapes(results: Sequence[Mapping[str, Json]], enough: int):
    shapes: dict[str, Counter] = {}
    types: Counter[tuple[str, str]] = Counter()
    for found in results:
        for tool, result in found.items():
            known = schema(tool, result)
            shapes.setdefault(tool, Counter())[tuple(sorted(known))] += 1
            types.update((name, kind) for name, kinds in known.items() for kind in kinds)
    known_types: dict[str, tuple[str, ...]] = {}
    for (name, kind), count in sorted(types.items()):
        if count >= enough:
            known_types[name] = (*known_types.get(name, ()), kind)
    known_shapes = {
        tool: tuple(sorted(s for s, n in counts.items() if n >= enough))
        for tool, counts in shapes.items()
    }
    return known_shapes, known_types


def _aliases(
    cases: Sequence[Fields], sources: Collection[str], kinds: Mapping[str, set[str]]
) -> set[str]:
    """Identifiers, and fields that name the same thing, such as a supplier's id and its name.

    A rule on one of them would memorise suppliers instead of learning what matters about them.
    """
    aliases = set(sources) | {CASE_ID}
    for name in kinds.keys() - aliases:
        if "string" not in kinds[name]:
            continue
        for source in sources:
            pairs = {(f.get(source), f[name]) for f in cases if f.get(name) is not None}
            left, right = ({p[i] for p in pairs} for i in (0, 1))
            if len(pairs) == len(left) == len(right) > 1:
                aliases.add(name)
                break
    return aliases


def _without_multiples(cases: Sequence[Fields], numbers: Sequence[str]) -> list[str]:
    """Drop a number that is another one of the same result times a constant, like a tax."""
    kept: list[str] = []
    for name in numbers:
        for other in kept:
            if _tool(other) != _tool(name):
                continue
            ratios = [feature_value(f"ratio({name}, {other})", f) for f in cases]
            known = [r for r in ratios if r is not None]
            if known and 0 < max(known) <= 1.01 * min(known):
                break
        else:
            kept.append(name)
    return kept


def _comparable(cases: Sequence[Fields], numbers: Sequence[str]) -> list[str]:
    """Ratios between two systems, for numbers of the same order of magnitude."""
    amounts = [name for name in numbers if not name.startswith("count(")]
    ratios = []
    for left, right in combinations(amounts, 2):
        if _tool(left) == _tool(right):
            continue
        name = f"ratio({left}, {right})"
        values = [v for f in cases if (v := feature_value(name, f)) is not None]
        if values and 0.2 <= median(values) <= 5:
            ratios.append(name)
    return ratios


def _tool(feature: str) -> str:
    return feature.rpartition("(")[2].partition(".")[0]


def _equalities(
    cases: Sequence[Fields], names: Sequence[str], enough: int
) -> tuple[tuple[tuple[str, str], ...], list[tuple[str, str]]]:
    """Pairs of texts that match in (almost) every case, and pairs whose match varies."""
    always, sometimes, covered = [], [], set()
    for left, right in combinations(names, 2):
        if left in covered or right in covered:
            continue
        pairs = [
            (f[left], f[right])
            for f in cases
            if f.get(left) is not None and f.get(right) is not None
        ]
        matches = Counter(a for a, b in pairs if same(a, b))
        different = len(pairs) - matches.total()
        if len(matches) < 2 or matches.total() < enough:
            continue
        if different >= enough:
            sometimes.append((left, right))
        elif different <= 0.1 * len(pairs):
            always.append((left, right))
            covered.add(right)
    return tuple(always), sometimes
