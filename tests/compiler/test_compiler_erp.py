"""The compiler on the real invoice environment, from traces that copy the truth with 1% errors."""

import pytest
from erp_traces import PerfectClassifier, compile_company, copy_truth, score

from deopt.compiler import ProgramExecutor, compile_traces
from deopt.erp import load
from deopt.erp.environment import TOOLS

LEARNED_FROM = 1_000


@pytest.fixture(scope="module")
def company():
    return load(seed=0, n=3_000, change="written_threshold", at=2_500)


@pytest.fixture(scope="module")
def by_wording(company):
    """Half of the wordings to learn from, the other half to test on."""
    usable = company.case_ids[:2_500]
    learn = [c for c in usable if company.wordings[c] % 2 == 0][:LEARNED_FROM]
    return learn, [c for c in usable if company.wordings[c] % 2 == 1][:500]


@pytest.fixture(scope="module")
def compiled(company, by_wording):
    classifier = PerfectClassifier(company)
    return compile_company(company, by_wording[0], classifier), classifier


def test_with_a_perfect_classifier(company, by_wording, compiled):
    program, classifier = compiled
    accuracy, handed_over = score(program, company, by_wording[1], classifier)
    assert accuracy >= 0.93 and handed_over <= 0.05


def test_without_a_classifier_it_hands_over_what_only_the_text_tells(company, by_wording):
    learn, test = by_wording
    program = compile_traces(copy_truth(company, learn, 0.01, 0), TOOLS)
    accuracy, handed_over = score(program, company, test, None)
    assert accuracy >= 0.85 and handed_over >= 0.1


def test_a_written_change_stops_the_program_at_the_first_read(company, compiled):
    executor = ProgramExecutor(*compiled)
    case_id = company.case_ids[2_500]
    outcome = executor.attempt(case_id, company.environment(case_id))
    assert outcome.trace.decision is None
    assert [b.kind for b in outcome.broken] == ["document"]
    assert len(outcome.trace.calls) == 1
