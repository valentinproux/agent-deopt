import numpy as np
import pytest

from deopt.monitor import BernoulliCusum, EDetector, SegmentedEDetector


def first_alarm(detector, observations):
    for i, z in enumerate(observations, 1):
        if detector.update(z):
            return i
    return len(observations) + 1


def test_expected_statistic_is_at_most_t_under_the_null():
    # E[M_t] <= t is the property the run-length guarantee rests on.
    # A mild alternative keeps the statistic light-tailed enough to average.
    rng = np.random.default_rng(0)
    values = []
    for _ in range(4_000):
        detector = EDetector(0.2, 1e12, multiples=(1.5,))
        for z in rng.random(20) < 0.2:
            detector.update(z)
        values.append(detector.value)
    assert np.mean(values) == pytest.approx(20, abs=4 * np.std(values) / np.sqrt(4_000))


def test_run_length_at_the_boundary_of_the_null():
    rng = np.random.default_rng(1)
    horizon = 2_000  # censoring makes the measured mean a lower bound
    times = [first_alarm(EDetector(0.04, 200), rng.random(horizon) < 0.04) for _ in range(300)]
    assert np.mean(times) >= 200


def test_detects_a_clear_change_quickly():
    rng = np.random.default_rng(2)
    times = [first_alarm(EDetector(0.04, 5_000), rng.random(500) < 0.3) for _ in range(200)]
    assert np.median(times) < 40


@pytest.mark.parametrize("bound,run_length", [(0, 100), (1, 100), (0.1, 1)])
def test_rejects_bad_parameters(bound, run_length):
    with pytest.raises(ValueError):
        EDetector(bound, run_length)


def test_rejects_negative_observations():
    with pytest.raises(ValueError):
        EDetector(0.1, 100).update(-1)


def test_one_segment_is_the_plain_detector():
    rng = np.random.default_rng(3)
    plain, segmented = EDetector(0.05, 1e9), SegmentedEDetector(("a",), 0.05, 1e9)
    for z in rng.random(200) < 0.1:
        plain.update(z)
        segmented.update("a", z)
    assert segmented.value == pytest.approx(plain.value)


def test_segments_name_the_culprit():
    rng = np.random.default_rng(4)
    detector = SegmentedEDetector(("a", "b"), 0.05, 1e9)
    for a, b in zip(rng.random(60) < 0.03, rng.random(60) < 0.5, strict=True):
        detector.update("a", a)
        detector.update("b", b)
    assert detector.worst == "b"


def test_cusum_ignores_clean_audits():
    cusum = BernoulliCusum(0.02, 0.1, 3)
    assert not any(cusum.update(0) for _ in range(1_000))
    assert any(cusum.update(1) for _ in range(3))
