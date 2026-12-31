import random

import pytest

from deopt.compiler.rules import Condition, learn_rules, roundest


@pytest.mark.parametrize(
    ("low", "high", "expected"),
    [(9_987.2, 10_012.9, 10_000), (1.0493, 1.0512, 1.05), (0, 1, 0), (-7.5, -2.1, -5), (2, 3, 2)],
)
def test_roundest(low, high, expected):
    assert roundest(low, high) == expected


def test_missing_values_follow_the_side_written_in_the_condition():
    assert Condition("x", ">", 3, or_missing=True).holds({})
    assert not Condition("x", ">", 3).holds({})
    assert Condition("x", "is not", "a", or_missing=True).holds({})
    assert Condition("x", "missing").holds({}) and not Condition("x", "present").holds({})


def decide(rules, case):
    return next(rule.action for rule in rules if all(c.holds(case) for c in rule.when))


def test_rules_reproduce_a_threshold_with_missing_values():
    rng = random.Random(0)
    cases = [{"x": rng.uniform(0, 100) if rng.random() < 0.8 else None} for _ in range(400)]
    actions = ["hold" if c["x"] is None else "pay" if c["x"] <= 40 else "manager" for c in cases]
    rules = learn_rules(cases, actions, ["x"], {}, 5, 0.8)
    assert [decide(rules, case) for case in cases] == actions
    assert sum(rule.support for rule in rules) == len(cases)


def test_a_decisive_fact_goes_first():
    rng = random.Random(0)
    cases = [
        {"x": rng.uniform(0, 100), "kind": rng.choice("abcdefgh"), "blocked": rng.random() < 0.05}
        for _ in range(600)
    ]
    limits = {kind: 10 * (i + 1) for i, kind in enumerate("abcdefgh")}
    actions = [
        "hold" if c["blocked"] else "pay" if c["x"] <= limits[c["kind"]] else "hold" for c in cases
    ]
    categories = {"kind": tuple("abcdefgh"), "blocked": (False, True)}
    rules = learn_rules(cases, actions, ["x"], categories, 5, 0.8)
    assert str(rules[0]) == "blocked is True" and rules[0].action == "hold"


def test_no_rule_where_the_traces_disagree():
    rng = random.Random(0)
    cases = [{"x": float(rng.random() < 0.5)} for _ in range(400)]
    actions = ["pay" if c["x"] else rng.choice(["hold", "manager"]) for c in cases]
    rules = learn_rules(cases, actions, ["x"], {}, 5, 0.8)
    assert decide(rules, {"x": 1.0}) == "pay"
    assert decide(rules, {"x": 0.0}) is None
