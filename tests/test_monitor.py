import numpy as np
import pytest

from deopt.monitor import EDetector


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
