from itertools import product

import numpy as np
import pandas as pd
import pytest

from deopt.amendment2 import BASE
from deopt.amendment4 import REBUILDS, calibrate, delays, detector
from deopt.experiment import CHANGE, prepare
from deopt.monitor import SegmentedEDetector
from deopt.runtime import holdout_misses, run

BY_NAME = {p.name: p for p in REBUILDS}


def test_sum_of_segments_grows_exactly_like_time_at_the_boundary():
    # Every sequence of five audits over two segments: the sum is worth 5, the average 2.5.
    bound = 0.1
    expected = 0.0
    for sequence in product(product("ab", (0.0, 1.0)), repeat=5):
        one = SegmentedEDetector(("a", "b"), bound, 1e9)
        for segment, z in sequence:
            one.update(segment, z)
        expected += one.value * np.prod([0.5 * (bound if z else 1 - bound) for _, z in sequence])
    assert expected == pytest.approx(5)


def test_unknown_segment_joins_at_its_first_audit():
    one = SegmentedEDetector(("a",), 0.05, 100)
    assert not one.update("new", 1.0)
    assert any(one.update("new", 1.0) for _ in range(5))
    assert one.worst == "new"


def test_calibration_agrees_with_running_the_detector_at_that_threshold():
    threshold, length = calibrate("cusum", 4.0, paths=20)
    rng, times = np.random.default_rng(10), []
    for _ in range(20):
        # Same draws as the calibration: it runs each path on to the highest threshold.
        highest, one = detector("cusum", 4.0), detector("cusum", threshold)
        step, found, alarm = 0, None, False
        while not alarm:
            step += 1
            z = float(rng.random() < 0.02)
            alarm = highest.update(z)
            if one.update(z) and found is None:
                found = step
        times.append(found)
    assert np.mean(times) == pytest.approx(length)


def test_cold_window_cannot_ring_before_it_is_full():
    thresholds = {"window": 0.061, "e": 1_000.0}
    cold = delays(thresholds, 0.5, warm=0, paths=30)
    warm = delays(thresholds, 0.5, warm=200, paths=30)
    assert cold["window"].min() == 50
    assert warm["window"].mean() < 15


def test_resume_audit_checks_everything_after_a_rebuild():
    s = prepare("reworded", 0)
    out = run(s.stream, s.reference, s.program, BY_NAME["resume_audit"], s.history.euros, 0, BASE)
    assert out.alarms[0] == (CHANGE, "document")
    assert out.reference_calls[CHANGE : CHANGE + 600].all()
    assert out.reference_calls[CHANGE + 600 : CHANGE + 1_600].mean() < 0.1


def test_fresh_test_can_only_prolong_a_rebuild():
    waits = {name: [] for name in ("audit", "fresh_test")}
    for name, seed in product(waits, range(5)):
        s = prepare("announced_late", seed, late_by=360)
        out = run(s.stream, s.reference, s.program, BY_NAME[name], s.history.euros, seed, BASE)
        waits[name].append(int(np.argmin(out.reference_calls[CHANGE:])))
    gaps = np.subtract(waits["fresh_test"], waits["audit"])
    assert (gaps >= 0).all() and gaps.any()


def test_holdout_keeps_time_order():
    frame = pd.DataFrame({"x": np.tile([0.0, 1.0], 50), "kind": "a"})
    decisions = np.tile([0, 1], 50)
    decisions[-3:] = 2
    misses = holdout_misses(frame, decisions, 0)
    assert len(misses) == 40 and misses[-3:].all() and not misses[:-3].any()
