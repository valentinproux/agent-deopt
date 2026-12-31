import numpy as np
import pytest

from deopt.program import Program
from deopt.runtime import POLICIES, run
from deopt.world import SCENARIOS, make_stream, reference_decisions

BY_NAME = {p.name: p for p in POLICIES}


def play(scenario, policy, seed=0):
    history = make_stream("stable", 999, n=2_000)
    program = Program(history.frame, reference_decisions(history.truth, 999), document=0)
    stream = make_stream(scenario, seed)
    reference = reference_decisions(stream.truth, seed)
    outcome = run(stream, reference, program, BY_NAME[policy], history.euros, seed)
    return stream, reference, outcome


@pytest.mark.parametrize("scenario", SCENARIOS)
@pytest.mark.parametrize("policy", list(BY_NAME))
def test_every_invoice_is_decided_and_reference_calls_are_accounted(scenario, policy):
    _, reference, outcome = play(scenario, policy)
    assert (outcome.decisions >= 0).all()
    called = outcome.reference_calls
    assert (outcome.decisions[called] == reference[called]).all()


def test_compiled_program_is_accurate_before_any_change():
    stream, _, outcome = play("stable", "compiled")
    assert (outcome.decisions != stream.truth).mean() < 0.03


def test_probe_reacts_on_the_first_invoice_after_the_document_changes():
    _, _, outcome = play("announced", "probes")
    assert outcome.alarms[0] == (4_000, "document")


def test_renamed_field_is_never_silent():
    _, _, outcome = play("renamed", "compiled")
    assert outcome.alarms[0] == (4_000, "fields")


def test_probes_are_blind_to_an_oral_change():
    _, _, stable = play("stable", "probes")
    _, _, oral = play("oral", "probes")
    unaudited = ~oral.reference_calls
    assert np.array_equal(stable.decisions[unaudited], oral.decisions[unaudited])
    assert stable.alarms == oral.alarms


def test_audit_budget_is_respected_when_nothing_changes():
    for policy in ("audit", "audit_eur"):
        _, _, outcome = play("stable", policy)
        assert outcome.reference_calls.mean() == pytest.approx(0.05, abs=0.012)
