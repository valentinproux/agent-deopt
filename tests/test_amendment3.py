from itertools import product

import numpy as np
import pytest

from deopt.amendment2 import BASE
from deopt.amendment3 import CHANGES, PERIODS, POLICIES, play, run_schedule
from deopt.experiment import prepare
from deopt.monitor import AlikeRule, CountAndEurosDetector, EDetector
from deopt.runtime import run

BY_NAME = {p.name: p for p in POLICIES}


@pytest.mark.parametrize("every", PERIODS)
def test_schedule_spends_the_budget_of_audits(every):
    s = prepare("oral", 0)
    out = run_schedule(s, every, first=every // 2, calls=1_000)
    assert out.reference_calls.sum() == pytest.approx(1_000, abs=len(out.alarms))
    called = out.reference_calls
    assert (out.decisions[called] == s.reference[called]).all()


def test_schedule_only_learns_from_the_past():
    s = prepare("oral", 0)
    early = run_schedule(s, 3_000, 1_000, 1_000)
    unchecked = s.program.run(s.stream.frame)
    assert np.array_equal(early.decisions[:1_000], unchecked[:1_000])
    # Blocks start at 1,000, 4,000, 7,000...: the second one sees only the new rule.
    wrong = early.decisions != s.stream.truth
    assert wrong[4_250:7_000].mean() < 0.06


def test_every_policy_of_a_seed_sees_the_same_change():
    rows = play("exemption", CHANGES[0], 0)
    calls = {r["policy"]: r["reference_calls"] for r in rows}
    assert calls["compiled"] == 0
    for every in PERIODS:
        assert calls[f"every_{every}"] == pytest.approx(calls["audit"], abs=12)


def test_mixed_audits_keep_the_average_budget():
    s = prepare("stable", 0)
    out = run(s.stream, s.reference, s.program, BY_NAME["mixed"], s.history.euros, 0, BASE)
    assert out.reference_calls.mean() == pytest.approx(0.05, abs=0.012)


def test_mixed_detector_is_the_average_on_a_shared_clock():
    rng = np.random.default_rng(0)
    both = CountAndEurosDetector(0.01, 1e9)
    count, euros = EDetector(0.01, 1e9), EDetector(0.01, 1e9)
    for z, w in zip(rng.random(300) < 0.05, rng.exponential(size=300), strict=True):
        both.update(float(z), w * z)
        count.update(float(z))
        euros.update(w * z)
    assert both.value == pytest.approx((count.value + euros.value) / 2)


def test_mixed_detector_grows_at_most_like_time_under_the_null():
    # Exact expectation over every sequence of 6 invoices, half of them audited in effect.
    bound, weights = 0.1, (0.5, 1.5)  # weights average to one, independent of disagreement
    outcomes = [(0.0, 0.0, 1 - bound)] + [(1.0, w, bound / 2) for w in weights]
    expected = 0.0
    for sequence in product(outcomes, repeat=6):
        detector = CountAndEurosDetector(bound, 1e9)
        for counted, weighed, _ in sequence:
            detector.update(counted, weighed)
        expected += detector.value * np.prod([p for *_, p in sequence])
    assert expected == pytest.approx(6)


def test_fifth_disagreement_of_the_same_kind_raises_the_alarm():
    rule = AlikeRule()
    assert not any(rule.update(0, 2) for _ in range(4))
    assert not any(rule.update(0, 1) for _ in range(4))
    assert rule.update(0, 2)
