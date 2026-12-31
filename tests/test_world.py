import numpy as np
import pytest

from deopt.world import HOLD, MANAGER, PAY, SCENARIOS, Rule, make_stream, reference_decisions


def test_rule_on_hand_checked_cases():
    euros = np.array([100.0, 10_001.0, 103.0, 20_000.0, 100.0])
    received = np.array([100.0, 10_001.0, 100.0, 0.0, 98.5])
    category = np.array(["it"] * 5)
    assert Rule().decide(euros, received, category).tolist() == [PAY, MANAGER, HOLD, HOLD, PAY]


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_nothing_differs_before_the_change(scenario):
    base = make_stream("stable", 3, n=1_000, change=400)
    other = make_stream(scenario, 3, n=1_000, change=400)
    assert base.frame.iloc[:400].equals(other.frame.iloc[:400])
    assert (base.truth[:400] == other.truth[:400]).all()
    assert (other.document[:400] == 0).all()


def test_oral_change_leaves_no_trace_in_what_the_agent_sees():
    base = make_stream("stable", 3)
    oral = make_stream("oral", 3)
    assert base.frame.equals(oral.frame)
    assert (base.document == oral.document).all()
    assert (base.truth != oral.truth).any()


def test_reworded_changes_the_document_only():
    base = make_stream("stable", 3)
    reworded = make_stream("reworded", 3)
    assert (base.truth == reworded.truth).all()
    assert reworded.document[-1] == 1


def test_cents_keeps_truth_in_euros():
    base = make_stream("stable", 3)
    cents = make_stream("cents", 3)
    assert (base.truth == cents.truth).all()
    assert np.allclose(cents.frame["amount"].iloc[-1], 100 * base.frame["amount"].iloc[-1])


def test_reference_error_rate():
    truth = np.zeros(100_000, dtype=int)
    assert abs((reference_decisions(truth, 0) != truth).mean() - 0.01) < 0.002
