import pytest

from deopt.study2.report import needed
from deopt.study2.scoring import Tally, baselines, floor, score


def test_the_three_parts_never_overlap(tuning, test_sample):
    assert (len(tuning.cases), len(test_sample.cases)) == (30, 100)
    assert tuning.learning == test_sample.learning
    phrasings = [
        {sample.company.files[case].invoice.message for case in sample.cases}
        for sample in (tuning, test_sample)
    ]
    assert not set.intersection(*phrasings)
    parts = [set(tuning.cases), set(test_sample.cases), set(tuning.learning), set(tuning.floor)]
    assert len(set.union(*parts)) == sum(map(len, parts))


def test_the_bound_matches_the_protocol():
    # The protocol announces 86 right decisions out of 100 for a floor of 78%.
    assert needed(100, 0.78) == 86
    # Closed forms: all right gives 0.05 ** (1 / n), and nothing right gives no guarantee.
    assert Tally(30, 30).lower_bound == pytest.approx(0.05 ** (1 / 30))
    assert Tally(0, 30).lower_bound == 0


def test_errors_are_sorted_by_seriousness(test_sample):
    company, cases = test_sample.company, test_sample.cases
    to_block = [case for case in cases if company.truth[case].decision.action == "hold"]
    result = score(company, dict.fromkeys(cases, "pay"))
    assert result.paid_wrongly == tuple(to_block)
    assert result.paid_wrongly_eur == pytest.approx(
        sum(company.files[case].invoice.total for case in to_block) / 100
    )
    assert result.by_action["pay"].rate == 1
    assert result.by_action["hold"].rate == result.by_action["manager"].rate == 0
    assert result.confusion["hold", "pay"] == len(to_block)
    assert sum(tally.total for tally in result.by_nature.values()) == len(cases)


def test_the_floor_is_measured_on_many_other_invoices(tuning, test_sample):
    # The naive Bayes learned the tuning phrasings: comparing with it there would mean nothing.
    assert len(baselines(test_sample)) == len(baselines(tuning)) + 1
    others = baselines(test_sample)
    assert len(test_sample.floor) == 5_000
    assert 0.7 < floor(test_sample) < 0.9
    assert all(len(other.right_cases) == other.overall.right for other in others.values())
