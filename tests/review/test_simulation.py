import numpy as np
import pytest

from deopt.review.simulation import simulate


@pytest.fixture(scope="module")
def runs():
    people = ("blind", "influenced", "avoiding")
    return {person: [simulate(seed, person=person) for seed in range(4)] for person in people}


def median_reviews(group):
    return np.median([run.reviews for run in group])


def test_alarm_follows_an_oral_change(runs):
    assert all(run.reviews for run in runs["blind"])
    assert median_reviews(runs["blind"]) < 100


def test_showing_the_program_first_delays_the_alarm(runs):
    assert median_reviews(runs["influenced"]) > 2 * median_reviews(runs["blind"])


def test_avoiding_hard_cases_shows_in_the_missing_rate(runs):
    assert all(run.missing_rate == 0 for run in runs["blind"])
    assert all(run.missing_rate > 0.03 for run in runs["avoiding"])
