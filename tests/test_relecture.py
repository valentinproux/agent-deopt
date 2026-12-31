"""Independent checks of the properties the study relies on."""

from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy.stats import binom

from deopt.experiment import one_seed, summarise
from deopt.monitor import EDetector, SegmentedEDetector
from deopt.program import Program
from deopt.runtime import POLICIES, SEGMENTS, Config, _amount_probability, _qualifies, run
from deopt.world import make_stream, reference_decisions

RESULTS = Path(__file__).parents[1] / "results"
NEVER = 1e18


def expected_statistic(rate_given_past, bound, length):
    """Exact E[M_t], summing over every sequence of audits."""
    total = 0.0
    for sequence in product((0, 1), repeat=length):
        detector, weight = EDetector(bound, NEVER), 1.0
        for t, z in enumerate(sequence):
            rate = rate_given_past(sequence[:t])
            weight *= rate if z else 1 - rate
            detector.update(z)
        total += weight * detector.value
    return total


@pytest.mark.parametrize("bound", [0.02, 0.04, 0.2])
def test_expected_statistic_equals_t_on_the_boundary(bound):
    # Exact, with all five bets: a simulated mean would be dominated by rare huge values.
    assert expected_statistic(lambda past: bound, bound, 8) == pytest.approx(8)


def test_expected_statistic_tolerates_dependence_on_the_past():
    # Only the conditional mean matters: audits need not be independent.
    bound = 0.2
    value = expected_statistic(lambda past: bound if sum(past) % 2 else bound / 4, bound, 8)
    assert value <= 8


def test_segments_never_exceed_the_budget():
    bound, shares = 0.1, {"a": 0.3, "b": 0.7}
    total = 0.0
    for sequence in product(product(shares, (0, 1)), repeat=5):
        detector, weight = SegmentedEDetector(tuple(shares), bound, NEVER), 1.0
        for segment, z in sequence:
            weight *= shares[segment] * (bound if z else 1 - bound)
            detector.update(segment, z)
        total += weight * detector.value
    assert total <= 5 + 1e-9


def test_amount_weighting_controls_the_rate_in_euros():
    # Disagreements hit large invoices only. The expectation stays at t provided the tolerance
    # is read as a share of euros, here 0.4, and not as a share of invoices, here 0.1.
    config = Config()
    euros = np.array([1_000.0] * 9 + [6_000.0])
    disagree = np.array([0.0] * 9 + [1.0])
    probability = _amount_probability(euros, euros, config)
    weight = euros / euros.mean()
    outcomes = []
    for w, p, d in zip(weight, probability, disagree, strict=True):
        outcomes += [(p / 10, config.audit_rate * w / p * d), ((1 - p) / 10, 0.0)]
    bound = config.audit_rate * (weight * disagree).mean()
    merged = pd.Series([p for p, _ in outcomes]).groupby([z for _, z in outcomes]).sum()
    total = 0.0
    for sequence in product(merged.items(), repeat=6):
        detector = EDetector(bound, NEVER)
        for z, _ in sequence:
            detector.update(z)
        total += np.prod([p for _, p in sequence]) * detector.value
    assert total == pytest.approx(6)


def test_repeated_qualification_keeps_the_total_error_level():
    # A union bound: it holds even though traces are reused from one attempt to the next.
    limit, total = Config().qualify_limit, 0.0
    for attempt in range(1, 20):
        trials = 160 + 80 * (attempt - 1)
        accepted = [e for e in range(trials) if _qualifies(e, trials, attempt, limit)]
        assert accepted == list(range(len(accepted)))
        total += binom.cdf(len(accepted) - 1, trials, limit)
    assert total <= 0.05


def play(stream, reference, policy):
    history = make_stream("stable", 999, n=2_000)
    program = Program(history.frame, reference_decisions(history.truth, 999), document=0)
    return run(stream, reference, program, policy, history.euros, 0)


@pytest.mark.parametrize("policy", [*POLICIES, SEGMENTS], ids=lambda p: p.name)
@pytest.mark.parametrize("scenario", ["oral", "exemption", "announced", "new_category", "cents"])
def test_no_decision_depends_on_the_future(scenario, policy):
    stable, changed = make_stream("stable", 0), make_stream(scenario, 0)
    before = play(stable, reference_decisions(stable.truth, 0), policy)
    after = play(changed, reference_decisions(changed.truth, 0), policy)
    assert np.array_equal(before.decisions[:4_000], after.decisions[:4_000])
    assert np.array_equal(before.reference_calls[:4_000], after.reference_calls[:4_000])


def test_audits_are_useless_when_the_reference_ignores_the_new_rule():
    audit = next(p for p in POLICIES if p.name == "audit")
    old_rule = reference_decisions(make_stream("stable", 0).truth, 0)
    assert play(make_stream("oral", 0), old_rule, audit).alarms == []


def test_published_summary_matches_the_published_runs():
    runs = pd.read_csv(RESULTS / "study1_runs.csv")
    summary = pd.read_csv(RESULTS / "study1_summary.csv")
    pd.testing.assert_frame_equal(summarise(runs), summary, check_dtype=False, rtol=1e-4)


@pytest.mark.parametrize("scenario", ["oral", "exemption"])
def test_published_runs_can_be_replayed(scenario):
    runs = pd.read_csv(RESULTS / "study1_runs.csv")
    published = runs[(runs["scenario"] == scenario) & (runs["seed"] == 0)].reset_index(drop=True)
    replayed = pd.DataFrame(one_seed(scenario, 0))
    pd.testing.assert_frame_equal(replayed, published, check_dtype=False, rtol=1e-4)
