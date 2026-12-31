import numpy as np
import pytest
from demo.api.engine import ALARMS, Engine
from demo.api.simulation import CHANGES, CONFIG, SIDES, Simulation, compiled_program

from deopt.runtime import POLICIES, Config, run
from deopt.world import SCENARIOS, make_stream, reference_decisions

BY_NAME = {p.name: p for p in POLICIES}
PAST_EUROS = np.ones(1)  # only used by the audit weighted by amount
N, CHANGE = 5_000, 1_300


def batch_run(stream, policy, seed, config):
    reference = reference_decisions(stream.truth, seed)
    program = compiled_program()
    return run(stream, reference, program, BY_NAME[policy], PAST_EUROS, seed, config)


def feed_all(engine, stream, seed, size):
    """Deliver the stream in groups, cut where the field name changes."""
    reference = reference_decisions(stream.truth, seed)
    draw = np.random.default_rng([seed, 3]).random(N)
    cuts = sorted({*range(0, N, size), N, stream.renamed_from or 0})
    verdicts = []
    for start, stop in zip(cuts, cuts[1:], strict=False):
        frame = stream.frame.iloc[start:stop]
        if stream.renamed_from is not None and start >= stream.renamed_from:
            frame = frame.rename(columns={"amount": "total_amount"})
        now = slice(start, stop)
        verdicts += engine.feed(frame, stream.document[now], reference[now], draw[now])
    return verdicts


def assert_same(engine, verdicts, expected):
    assert [v.action for v in verdicts] == expected.decisions.tolist()
    assert [v.source != "program" for v in verdicts] == expected.reference_calls.tolist()
    assert [(e.index, e.kind) for e in engine.events if e.kind in ALARMS] == expected.alarms


@pytest.mark.parametrize("scenario", SCENARIOS)
@pytest.mark.parametrize("policy", ["compiled", "probes", "window", "audit"])
def test_live_engine_matches_the_batch_runtime(scenario, policy):
    stream = make_stream(scenario, seed=1, n=N, change=CHANGE)
    engine = Engine(compiled_program(), BY_NAME[policy], CONFIG)
    verdicts = feed_all(engine, stream, seed=1, size=37)
    assert_same(engine, verdicts, batch_run(stream, policy, 1, CONFIG))


def test_match_holds_when_rebuilds_are_rejected():
    config = Config(tolerated_disagreement=0.02, run_length=1_000, qualify_limit=0.035)
    stream = make_stream("oral", seed=2, n=N, change=CHANGE)
    engine = Engine(compiled_program(), BY_NAME["audit"], config)
    verdicts = feed_all(engine, stream, seed=2, size=50)
    assert "rejected" in [e.kind for e in engine.events]
    assert_same(engine, verdicts, batch_run(stream, "audit", 2, config))


def test_match_holds_when_fields_change_during_a_rebuild():
    stream = make_stream("oral", seed=1, n=N, change=CHANGE)
    engine = Engine(compiled_program(), BY_NAME["audit"], CONFIG)
    feed_all(engine, stream, seed=1, size=100)
    alarm = next(e.index for e in engine.events if e.kind == "audit")
    stream.renamed_from = alarm + 150
    engine = Engine(compiled_program(), BY_NAME["audit"], CONFIG)
    verdicts = feed_all(engine, stream, seed=1, size=100)
    assert_same(engine, verdicts, batch_run(stream, "audit", 1, CONFIG))


@pytest.mark.parametrize("name", CHANGES)
def test_changing_a_rule_live_gives_the_stream_of_the_study(name):
    simulation = Simulation(seed=3, horizon=N)
    simulation.advance(CHANGE)
    simulation.change_rule(name)
    while simulation.position < N:
        simulation.advance(10)
    stream = make_stream(name, seed=3, n=N, change=CHANGE)
    for side, policy in SIDES.items():
        expected = batch_run(stream, policy, 3, CONFIG)
        assert_same(simulation.engines[side], simulation.verdicts[side], expected)
        wrong = (expected.decisions == 0) & (stream.truth != 0)
        shown = simulation.snapshot()["sides"][side]["wrongly_paid"]
        assert shown == pytest.approx(stream.euros[wrong].sum())


def test_changes_add_up_and_leave_the_past_alone():
    simulation = Simulation(seed=4, horizon=2_000)
    simulation.advance(500)
    before = simulation.stream.truth[:500].copy()
    simulation.change_rule("exemption")
    simulation.advance(100)
    simulation.change_rule("oral")
    stream = simulation.stream
    assert (stream.truth[:500] == before).all()
    later = np.arange(2_000) >= 600
    assert (stream.truth[later & (stream.frame["category"] == "transport")] != 0).all()
    assert (stream.truth[later & (stream.euros > 5_000)] != 0).all()
    with pytest.raises(ValueError):
        simulation.change_rule("oral")


def test_state_goes_from_fast_to_fallback_to_rebuilding_and_back():
    simulation = Simulation(seed=0)
    simulation.advance(300)
    simulation.change_rule("announced")
    seen = [simulation.engines["monitored"].state]
    for _ in range(50):
        simulation.advance(10)
        state = simulation.engines["monitored"].state
        if state != seen[-1]:
            seen.append(state)
    assert seen == ["fast", "fallback", "rebuilding", "fast"]
    assert simulation.engines["unmonitored"].state == "fast"
