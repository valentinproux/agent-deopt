"""Turn disagreements into a sentence that helps to write the missing rule.

No model: every description of the form "same value of one field, amount within a range" is tried,
and the one kept covers the most disagreements while fitting the fewest agreements.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from itertools import combinations_with_replacement, product

from deopt.contracts import Action, Json

_VERBS = {"pay": "pays", "hold": "holds the invoice", "manager": "asks for a manager"}


@dataclass(frozen=True)
class Reading:
    """One case seen by the program and by a person."""

    case_id: str
    program: Action
    person: Action
    facts: Mapping[str, Json]


@dataclass(frozen=True)
class Description:
    same: tuple[str, Json] | None = None  # a field and the value shared by the cases
    within: tuple[str, float, float] | None = None  # a field and its bounds, both included

    def fits(self, reading: Reading) -> bool:
        if self.same and reading.facts.get(self.same[0]) != self.same[1]:
            return False
        if self.within is None:
            return True
        name, low, high = self.within
        value = reading.facts.get(name)
        return value is not None and low <= value <= high

    def __str__(self) -> str:
        traits = [str(self.same[1])] if self.same else []
        if self.within:
            name, low, high = self.within
            traits.append(f"{name} between {low:,.10g} and {high:,.10g}")
        return ", ".join(traits) or "all kinds of invoices"


@dataclass(frozen=True)
class Pattern:
    program: Action
    person: Action
    description: Description
    covered: tuple[str, ...]
    total: int  # all disagreements, whatever the pattern
    fitting_agreements: int  # same description and same program action, yet the person agreed
    agreements: int  # agreements with the same program action
    closest_below: float | None  # largest agreed value under the range: a limit lies in between

    def sentence(self) -> str:
        return (
            f"{len(self.covered)} of {self.total} disagreements: {self.description}."
            f" The program {_VERBS[self.program]}, the person {_VERBS[self.person]}."
        )


def explain(readings: Sequence[Reading], smallest: int = 2) -> list[Pattern]:
    """Describe the disagreements, one group after the other, until too few are left.

    A description that fits as many agreements as disagreements explains nothing: it is dropped.
    """
    disagreements = [r for r in readings if r.program != r.person]
    left, patterns = disagreements, []
    while left:
        (program, person), count = Counter((r.program, r.person) for r in left).most_common(1)[0]
        if count < smallest:
            break
        group = [r for r in left if (r.program, r.person) == (program, person)]
        agreed = [r for r in readings if r.program == r.person == program]
        best = max(_descriptions(group), key=_quality(group, agreed, smallest))
        covered = tuple(r.case_id for r in group if best.fits(r))
        fitting = sum(best.fits(r) for r in agreed)
        if len(covered) <= fitting:
            left = [r for r in left if r not in group]
            continue
        patterns.append(
            Pattern(
                program=program,
                person=person,
                description=best,
                covered=covered,
                total=len(disagreements),
                fitting_agreements=fitting,
                agreements=len(agreed),
                closest_below=_closest_below(best, agreed),
            )
        )
        left = [r for r in left if r.case_id not in covered]
    return patterns


def _descriptions(group: Sequence[Reading]) -> Iterator[Description]:
    values: dict[str, set] = {}
    for reading in group:
        for name, value in reading.facts.items():
            values.setdefault(name, set()).add(value)
    same, ranges = [None], [None]
    for name, seen in values.items():
        if all(isinstance(value, int | float) for value in seen):
            pairs = combinations_with_replacement(sorted(seen), 2)
            bounds = {(_round(a, math.floor), _round(b, math.ceil)) for a, b in pairs}
            ranges += [(name, low, high) for low, high in sorted(bounds)]
        else:
            same += [(name, value) for value in sorted(seen, key=str)]
    return (Description(*traits) for traits in product(same, ranges))


def _quality(
    group: Sequence[Reading], agreed: Sequence[Reading], smallest: int
) -> Callable[[Description], tuple[bool, int, int]]:
    """Cases explained minus agreements wrongly caught; on a tie, the shortest description."""

    def quality(description: Description) -> tuple[bool, int, int]:
        covered = sum(description.fits(r) for r in group)
        wrong = sum(description.fits(r) for r in agreed)
        traits = (description.same is not None) + (description.within is not None)
        return covered >= smallest, covered - wrong, -traits

    return quality


def _closest_below(description: Description, agreed: Sequence[Reading]) -> float | None:
    if description.within is None:
        return None
    name, low, _ = description.within
    comparable = [r.facts[name] for r in agreed if Description(description.same).fits(r)]
    return max((value for value in comparable if value < low), default=None)


def _round(value: float, towards: Callable[[float], int]) -> float:
    """Round to half a unit of the leading digit: 5,120 gives 5,000 or 5,500."""
    if value == 0:
        return 0.0
    step = 10 ** math.floor(math.log10(abs(value))) / 2
    return towards(value / step) * step
