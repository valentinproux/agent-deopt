"""The compiled program: a plan, a few rules, and the assumptions they rest on.

It is plain data. The JSON form is versioned, readable, and loads back to an equal program.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from typing import Literal

from deopt.compiler.features import (
    case_fields,
    feature_value,
    label,
    same,
    schema,
    type_name,
)
from deopt.compiler.plan import Binding, Step, scalars_of
from deopt.compiler.rules import Condition, Rule
from deopt.contracts import Json

FORMAT = "deopt-program"
VERSION = 1


def fingerprint(document: Json) -> str:
    text = json.dumps(document, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(text.encode()).hexdigest()


@dataclass(frozen=True)
class TextLabel:
    """The only step that may need a model: turn a free text into one of these labels."""

    name: str
    fields: tuple[str, ...]
    labels: tuple[str, ...]


@dataclass(frozen=True)
class Assumptions:
    documents: Mapping[str, str]
    shapes: Mapping[str, tuple[tuple[str, ...], ...]]
    types: Mapping[str, tuple[str, ...]]
    categories: Mapping[str, tuple[Json, ...]]
    ranges: Mapping[str, tuple[float, float]]
    equal: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class Broken:
    kind: Literal["document", "shape", "type", "category", "range", "equality", "tool", "rule"]
    where: str
    detail: str


@dataclass(frozen=True)
class Program:
    plan: tuple[Step, ...]
    texts: tuple[TextLabel, ...]
    rules: tuple[Rule, ...]
    assumptions: Assumptions
    evidence: Mapping[str, int]

    def decide(self, fields: Mapping[str, Json]) -> Rule:
        return next(rule for rule in self.rules if all(c.holds(fields) for c in rule.when))

    def broken_assumptions(
        self,
        case_id: str,
        results: Mapping[str, Json],
        labels: Mapping[str, str] | None = None,
    ) -> list[Broken]:
        """What this case contradicts, given the tool results read so far and the text labels.

        An empty list does not prove the program right: a rule can change without any trace here.
        """
        known, broken = self.assumptions, []
        for tool, expected in known.documents.items():
            if tool in results and fingerprint(results[tool]) != expected:
                broken.append(Broken("document", tool, "content changed since compilation"))
        for tool, shapes in known.shapes.items():
            if tool not in results:
                continue
            found = schema(tool, results[tool])
            if tuple(sorted(found)) not in shapes:
                expected = {name for shape in shapes for name in shape}
                new, gone = sorted(found.keys() - expected), sorted(expected - found.keys())
                broken.append(Broken("shape", tool, f"new {new}, absent {gone}"))
            for name, types in found.items():
                unknown = types - set(known.types.get(name, types))
                if unknown:
                    broken.append(Broken("type", name, f"unexpected {sorted(unknown)}"))

        fields = case_fields(case_id, results)
        fields.update({label(name): value for name, value in (labels or {}).items()})
        for name, values in known.categories.items():
            value = fields.get(name)
            if value is not None and not any(same(value, v) for v in values):
                broken.append(Broken("category", name, f"unknown value {value!r}"))
        for name, (low, high) in known.ranges.items():
            value = feature_value(name, fields)
            if type_name(value) == "number" and not low <= value <= high:
                broken.append(Broken("range", name, f"{value} outside [{low}, {high}]"))
        for left, right in known.equal:
            a, b = fields.get(left), fields.get(right)
            if a is not None and b is not None and not same(a, b):
                broken.append(Broken("equality", right, f"{b!r} differs from {left} = {a!r}"))
        broken.extend(self._diverging_sources(scalars_of(case_id, results)))
        return broken

    def _diverging_sources(self, scalars: Mapping[str, Json]) -> list[Broken]:
        broken = []
        for step in self.plan:
            for binding in step.bindings:
                chosen = binding.resolve(scalars)
                for rival in binding.rivals:
                    other = scalars.get(rival)
                    if chosen is not None and other is not None and not same(chosen, other):
                        detail = f"{other!r} differs from {chosen!r}, origin of {step.tool}"
                        broken.append(Broken("equality", rival, f"{detail}.{binding.argument}"))
        return broken

    def describe(self) -> str:
        lines = ["Plan"]
        for step in self.plan:
            origins = [
                f"{b.argument} = {json.dumps(b.value) if b.origin == 'constant' else b.value}"
                f" [{b.support}/{b.seen}]"
                for b in step.bindings
            ]
            lines.append(f"  {step.tool}({', '.join(origins)})")
        lines += [
            f"  label({t.name}) = {' | '.join(t.labels)}, read in {', '.join(t.fields)}"
            for t in self.texts
        ]
        lines.append("Rules")
        for rule in self.rules:
            lines.append(
                f"  {rule.action or 'ask the agent'} when {rule}"
                f" [{rule.support} traces, {rule.agreement:.0%}]"
            )
        return "\n".join(lines)

    def to_json(self) -> str:
        content = {"format": FORMAT, "version": VERSION, **asdict(self)}
        return json.dumps(content, indent=2, ensure_ascii=False, allow_nan=False) + "\n"

    @classmethod
    def from_json(cls, text: str) -> Program:
        raw = json.loads(text)
        if (raw.get("format"), raw.get("version")) != (FORMAT, VERSION):
            raise ValueError(f"not a {FORMAT} version {VERSION} file")
        known = raw["assumptions"]
        return cls(
            plan=tuple(
                Step(
                    s["tool"],
                    tuple(Binding(**{**b, "rivals": tuple(b["rivals"])}) for b in s["bindings"]),
                    s["seen"],
                )
                for s in raw["plan"]
            ),
            texts=tuple(
                TextLabel(t["name"], tuple(t["fields"]), tuple(t["labels"])) for t in raw["texts"]
            ),
            rules=tuple(
                Rule(**{**r, "when": tuple(Condition(**c) for c in r["when"])})
                for r in raw["rules"]
            ),
            assumptions=Assumptions(
                documents=known["documents"],
                shapes={k: _tuples(v) for k, v in known["shapes"].items()},
                types={k: tuple(v) for k, v in known["types"].items()},
                categories={k: tuple(v) for k, v in known["categories"].items()},
                ranges={k: tuple(v) for k, v in known["ranges"].items()},
                equal=_tuples(known["equal"]),
            ),
            evidence=raw["evidence"],
        )


def _tuples(rows: Sequence[Sequence]) -> tuple[tuple, ...]:
    return tuple(tuple(row) for row in rows)
