import numpy as np
import pandas as pd
import pytest

from deopt.amendment2 import (
    BASE,
    REBUILDS,
    RESPONSES,
    TOLERANCES,
    Resampler,
    check,
    interval,
    share,
)
from deopt.experiment import CHANGE, prepare
from deopt.runtime import run, upper_bound
from deopt.world import LATE_BY, LATER_SCENARIOS, RAMP, SECOND_CHANGE, make_stream

BY_NAME = {p.name: p for p in (*RESPONSES, *REBUILDS, *TOLERANCES)}


def play(scenario, policy, seed=0, config=BASE, **kwargs):
    s = prepare(scenario, seed)
    policy = BY_NAME[policy]
    out = run(s.stream, s.reference, s.program, policy, s.history.euros, seed, config, **kwargs)
    return s, out


@pytest.mark.parametrize("scenario", LATER_SCENARIOS)
@pytest.mark.parametrize("policy", list(BY_NAME))
def test_every_invoice_is_decided_and_reference_calls_are_accounted(scenario, policy):
    s, out = play(scenario, policy)
    assert (out.decisions >= 0).all()
    called = out.reference_calls
    assert (out.decisions[called] == s.reference[called]).all()


def test_late_rule_starts_after_its_document():
    late, stable = make_stream("announced_late", 0), make_stream("stable", 0)
    assert late.document[CHANGE] == 1 and late.document[CHANGE - 1] == 0
    changed = np.flatnonzero(late.truth != stable.truth)
    assert CHANGE + LATE_BY <= changed[0] < CHANGE + LATE_BY + 100


def test_gradual_change_grows_from_nothing_to_the_full_rule():
    gradual, oral, stable = (make_stream(s, 0) for s in ("gradual", "oral", "stable"))
    affected = oral.truth != stable.truth
    moved = gradual.truth != stable.truth
    first, last = slice(CHANGE, CHANGE + RAMP // 4), slice(CHANGE + 3 * RAMP // 4, CHANGE + RAMP)
    assert moved[first].sum() < 0.25 * affected[first].sum()
    assert moved[last].sum() > 0.75 * affected[last].sum()
    assert np.array_equal(gradual.truth[CHANGE + RAMP :], oral.truth[CHANGE + RAMP :])


@pytest.mark.parametrize("scenario", list(SECOND_CHANGE))
def test_second_change_adds_to_the_first(scenario):
    both, oral = make_stream(scenario, 0), make_stream("oral", 0)
    second = CHANGE + SECOND_CHANGE[scenario]
    assert np.array_equal(both.truth[:second], oral.truth[:second])
    assert (both.truth[second:] != oral.truth[second:]).any()


@pytest.mark.parametrize(("policy", "rate"), [("probation_20", 0.2), ("probation_100", 1.0)])
def test_probation_raises_audits_for_a_fixed_budget_then_stops(policy, rate):
    # A loose tolerance keeps chance alarms out: only the audit schedule is under test.
    _, out = play("reworded", policy, tolerance=0.06)
    length = round(200 / rate)
    assert out.alarms == []
    during = out.reference_calls[CHANGE : CHANGE + length]
    assert during.mean() == pytest.approx(rate, abs=0.05)
    assert out.reference_calls[CHANGE + length :].mean() < 0.09


def test_probation_lets_the_detector_catch_a_real_change():
    _, out = play("announced", "probation_100")
    position, kind = out.alarms[0]
    assert kind == "audit"
    assert CHANGE < position < CHANGE + 200


def test_tolerance_of_the_first_program_can_be_given():
    _, strict = play("stable", "fixed", tolerance=0.001)
    _, loose = play("stable", "fixed", tolerance=0.05)
    assert strict.alarms and not loose.alarms


def test_upper_bound_covers_the_observed_rate():
    assert upper_bound(0, 59) == pytest.approx(0.05, abs=0.001)  # the "rule of three"
    assert upper_bound(5, 100) > 0.05
    assert upper_bound(10, 10) == 1.0


def runs_table():
    base = np.arange(1.0, 21.0)
    rows = []
    for policy, factor in (("compiled", 10.0), ("audit", 1.0)):
        rows += [
            {"seed": s, "policy": policy, "scenario": "x", "euros_wrongly_paid": factor * v}
            for s, v in enumerate(base)
        ]
    return pd.DataFrame(rows).sample(frac=1, random_state=0)


def test_bootstrap_is_paired_by_seed():
    # Losses vary twentyfold between seeds but their ratio does not: pairing must cancel it.
    values = interval(Resampler(runs_table(), 200).reduction("audit", scenario="x"))
    assert values == pytest.approx((0.9, 0.9, 0.9))


def test_bootstrap_refuses_incomplete_cells():
    with pytest.raises(ValueError, match="one run per seed"):
        Resampler(runs_table().iloc[1:], 10).reduction("audit", scenario="x")


def test_share_interval_handles_the_extremes():
    assert share(np.zeros(40)) == pytest.approx((0.0, 0.0, 0.088), abs=0.001)
    assert share(np.ones(40)) == pytest.approx((1.0, 0.912, 1.0), abs=0.001)


@pytest.mark.parametrize(
    ("values", "sign", "verdict"),
    [
        ((0.9, 0.85, 0.95), ">", "confirmed"),
        ((0.9, 0.75, 0.95), ">", "undecided"),
        ((0.7, 0.60, 0.75), ">", "rejected"),
        ((0.7, 0.60, 0.75), "<", "confirmed"),
        ((0.9, 0.85, 0.95), "<", "rejected"),
    ],
)
def test_verdict_follows_the_protocol(values, sign, verdict):
    assert check("X", "q", values, sign, 0.8)["verdict"] == verdict
