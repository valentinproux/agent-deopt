"""Decision rules a person can read, learned from traces by a decision tree."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Literal

import numpy as np
from sklearn.base import clone
from sklearn.model_selection import GridSearchCV, KFold, cross_val_predict
from sklearn.tree import DecisionTreeClassifier

from deopt.compiler.features import feature_value, same
from deopt.contracts import Action, Json

Operator = Literal["<=", ">", "is", "is not", "present", "missing"]

# Extra correct cases a fact must bring to go first. Below, it may just fit a few mistakes.
MIN_GAIN = 3

# How far a threshold may move to reach a number of the document, relative to its value.
CITED_REACH = 0.05


@dataclass(frozen=True)
class Condition:
    feature: str
    operator: Operator
    value: Json = None
    or_missing: bool = False

    def holds(self, fields: Mapping[str, Json]) -> bool:
        value = feature_value(self.feature, fields)
        if self.operator in ("present", "missing"):
            return (value is None) == (self.operator == "missing")
        if value is None:
            return self.or_missing
        if self.operator in ("is", "is not"):
            return same(value, self.value) == (self.operator == "is")
        return value <= self.value if self.operator == "<=" else value > self.value

    def __str__(self) -> str:
        value = "" if self.operator in ("present", "missing") else f" {self.value}"
        text = f"{self.feature} {self.operator}{value}"
        return f"({text} or missing)" if self.or_missing and self.operator in "<=>" else text


@dataclass(frozen=True)
class Rule:
    """`action` is None where the traces disagree too much: the agent keeps those cases."""

    action: Action | None
    when: tuple[Condition, ...]
    support: int
    agreement: float

    def __str__(self) -> str:
        return " and ".join(map(str, self.when)) or "always"


def learn_rules(
    cases: Sequence[Mapping[str, Json]],
    actions: Sequence[Action],
    numeric: Sequence[str],
    categories: Mapping[str, Sequence[Json]],
    min_support: int,
    min_agreement: float,
    cited: Sequence[float] = (),
) -> tuple[Rule, ...]:
    """Rules to try in order: decisive facts, then the leaves of a tree, which cover the rest.

    `cited` are numbers written in the rules document. A learned threshold moves to the closest
    one when the traces do not object.
    """
    tests, matrix = _tests(cases, numeric, categories)
    labels = np.asarray(actions)
    rows = np.arange(len(labels))
    first: list[Rule] = []
    while True:
        model = _grow(matrix[rows], labels[rows], min_support)
        guesses = cross_val_predict(clone(model), matrix[rows], labels[rows], cv=_folds(rows))
        found = _decisive_fact(tests, matrix[rows], labels[rows], guesses, min_support)
        if found is None:
            break
        rule, covered = found
        first.append(rule)
        rows = rows[~covered]
    matrix, labels = matrix[rows], labels[rows]
    cuts = _cited_cuts(model.tree_, tests, matrix, labels, cited)
    rest = _read_tree(model.tree_, cuts, tests, matrix, labels, min_agreement)
    return (*first, *sorted(rest, key=lambda rule: -rule.support))


def _folds(rows: np.ndarray) -> KFold:
    return KFold(min(5, len(rows)), shuffle=True, random_state=0)


def _grow(matrix: np.ndarray, labels: np.ndarray, min_support: int) -> DecisionTreeClassifier:
    search = GridSearchCV(
        DecisionTreeClassifier(min_samples_leaf=min_support, random_state=0),
        # Strongest pruning first: on a tie, the smallest tree wins.
        {"ccp_alpha": [0.02, 0.01, 0.005, 0.002, 0.001, 0.0]},
        cv=_folds(labels),
    )
    return search.fit(matrix, labels).best_estimator_


def _decisive_fact(tests, matrix, labels, guesses, min_support) -> tuple[Rule, np.ndarray] | None:
    """A single fact that settles its cases better than the tree does on cases it has not seen.

    A tree has to relearn "suspended supplier: hold" in each branch, from a few traces each time.
    Placed first, the same rule uses all of them.
    """
    best, best_gain = None, MIN_GAIN
    for column, (name, category) in enumerate(tests):
        covered = matrix[:, column] == 1.0
        if category is None or not min_support <= covered.sum() <= len(labels) - min_support:
            continue
        names, counts = np.unique(labels[covered], return_counts=True)
        gain = counts.max() - (guesses[covered] == labels[covered]).sum()
        if gain >= best_gain:
            support = int(covered.sum())
            rule = Rule(
                str(names[counts.argmax()]),
                (Condition(name, "is", category),),
                support,
                round(float(counts.max() / support), 3),
            )
            best, best_gain = (rule, covered), gain + 1
    return best


def _go_left(tree, node: int, column: np.ndarray, cuts: Mapping[int, float]) -> np.ndarray:
    if node in cuts:
        low = column <= cuts[node]
    else:
        # The tree compares in single precision.
        low = column.astype(np.float32) <= tree.threshold[node]
    return np.where(np.isnan(column), bool(tree.missing_go_to_left[node]), low)


def _errors(tree, node: int, cuts, matrix: np.ndarray, labels: np.ndarray) -> float:
    """Traces that disagree with the majority of their leaf. Infinite if a leaf is empty."""
    if len(labels) == 0:
        return math.inf
    if tree.children_left[node] == -1:
        return len(labels) - np.unique(labels, return_counts=True)[1].max()
    left = _go_left(tree, node, matrix[:, tree.feature[node]], cuts)
    return sum(
        _errors(tree, child, cuts, matrix[side], labels[side])
        for child, side in ((tree.children_left[node], left), (tree.children_right[node], ~left))
    )


def _cited_cuts(tree, tests, matrix, labels, cited: Sequence[float]) -> dict[int, float]:
    """Nodes whose threshold can be a cited number without more errors on the traces."""
    cuts: dict[int, float] = {}
    errors = _errors(tree, 0, cuts, matrix, labels)
    for node in range(tree.node_count):
        if tree.children_left[node] == -1 or tests[tree.feature[node]][1] is not None:
            continue
        learned = tree.threshold[node]
        close = [c for c in cited if abs(c - learned) <= CITED_REACH * abs(learned)]
        trials = [
            (_errors(tree, 0, {**cuts, node: c}, matrix, labels), abs(c - learned), c)
            for c in close
        ]
        if trials and min(trials)[0] <= errors:
            errors, _, cuts[node] = min(trials)
    return cuts


def _read_tree(tree, cuts, tests, matrix, labels, min_agreement) -> list[Rule]:
    """One rule per leaf."""
    rules: list[Rule] = []

    def visit(node: int, rows: np.ndarray, path: tuple[Condition, ...]) -> None:
        if tree.children_left[node] == -1:
            names, counts = np.unique(labels[rows], return_counts=True)
            agreement = float(counts.max() / counts.sum())
            action = str(names[counts.argmax()]) if agreement >= min_agreement else None
            rules.append(Rule(action, _merge(path), len(rows), round(agreement, 3)))
            return
        column = tree.feature[node]
        values = matrix[rows, column]
        left = _go_left(tree, node, values, cuts)
        below, above = _split(tests[column], values, left, tree.threshold[node], cuts.get(node))
        visit(tree.children_left[node], rows[left], (*path, below))
        visit(tree.children_right[node], rows[~left], (*path, above))

    visit(0, np.arange(len(labels)), ())
    return rules


def _tests(cases, numeric, categories) -> tuple[list[tuple[str, Json]], np.ndarray]:
    """One column per number and per known category value, without constants or duplicates."""
    candidates = [((name, None), [feature_value(name, c) for c in cases]) for name in numeric]
    for name, known in categories.items():
        values = [feature_value(name, c) for c in cases]
        candidates += [((name, k), [float(same(v, k)) for v in values]) for k in known]
    # A tree only sees the order of the values, either way: a total with and without tax, or a
    # ratio and its inverse, are one column. The first is kept. Categories stay as they are.
    unique: dict[bytes, tuple[tuple[str, Json], np.ndarray]] = {}
    for test, values in candidates:
        column = np.array(values, dtype=float)
        order = np.unique(column, return_inverse=True)[1]
        if order.any():
            missing = np.isnan(column)
            inverse = np.where(missing, order, order[~missing].max(initial=0) - order)
            keys = [ranks.tobytes() + missing.tobytes() for ranks in (order, inverse)]
            if test[1] is not None or keys[1] not in unique:
                unique.setdefault(keys[0], (test, column))
    if not unique:
        return [("", None)], np.zeros((len(cases), 1))
    tests, columns = zip(*unique.values(), strict=True)
    return list(tests), np.column_stack(columns)


def _split(
    test: tuple[str, Json],
    values: np.ndarray,
    left: np.ndarray,
    threshold: float,
    cited: float | None,
) -> tuple[Condition, Condition]:
    name, category = test
    if category is not None:
        return Condition(name, "is not", category, or_missing=True), Condition(name, "is", category)
    if math.isinf(threshold):
        return Condition(name, "present"), Condition(name, "missing")
    known = ~np.isnan(values)
    low, high = values[left & known].max(), values[~left & known].min()
    cut = cited
    if cut is None:
        cut = roundest(float(low), float(high)) if low < high else float(threshold)
    missing_left = bool((left & ~known).any())
    missing_right = bool((~left & ~known).any())
    return (
        Condition(name, "<=", cut, or_missing=missing_left),
        Condition(name, ">", cut, or_missing=missing_right),
    )


def roundest(low: float, high: float) -> float:
    """The number with the fewest digits in [low, high).

    Any cut in the gap fits the traces equally well. Companies write 10000, not 10003.27.
    """
    middle = (low + high) / 2
    for power in range(15, -13, -1):
        unit = 10.0**power
        for multiple in (round(middle / unit), math.ceil(low / unit)):
            cut = float(f"{multiple}e{power}")
            if low <= cut < high:
                return cut
    return low


def _merge(path: Sequence[Condition]) -> tuple[Condition, ...]:
    """Drop conditions implied by others on the same feature."""
    merged: dict[tuple, Condition] = {}
    named = {c.feature for c in path if c.operator == "is"}
    for condition in path:
        if condition.operator == "is not" and condition.feature in named:
            continue
        bound = condition.operator in ("<=", ">")
        key = (condition.feature, condition.operator, None if bound else str(condition.value))
        if bound and key in merged:
            other = merged[key]
            tightest = min if condition.operator == "<=" else max
            condition = replace(
                condition,
                value=tightest(condition.value, other.value),
                or_missing=condition.or_missing and other.or_missing,
            )
        merged[key] = condition
    return tuple(merged.values())
