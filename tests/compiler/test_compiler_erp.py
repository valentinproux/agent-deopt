"""The compiler on the invoice environment, from traces that copy the truth with 1% errors.

Learned on the `train` wordings, scored on `test`. See `measure_erp.py` for the full figures.
"""

import pytest
from erp_traces import PerfectClassifier, compile_company, judge, near_limit, score

from deopt.compiler import ProgramExecutor
from deopt.erp import load


@pytest.fixture(scope="module")
def train():
    return load(seed=1, n=1_000, wordings="train")


@pytest.fixture(scope="module")
def test():
    return load(seed=101, n=800, change="written_threshold", at=600, wordings="test")


@pytest.fixture(scope="module")
def compiled(train, test):
    classifier = PerfectClassifier(train, test)
    return compile_company(train, train.case_ids, classifier), classifier


def test_with_a_perfect_classifier(test, compiled):
    program, classifier = compiled
    verdicts = judge(program, test, test.case_ids[:600], classifier)
    accuracy, handed_over = score(verdicts.values())
    assert accuracy >= 0.95 and handed_over <= 0.15
    near, _ = score([v for case_id, v in verdicts.items() if near_limit(test, case_id)])
    # 0.84 on these 600 invoices since version 3 of the environment, which has harder limits.
    assert near >= 0.8


def test_without_a_classifier_it_hands_over_what_only_the_text_tells(train, test):
    program = compile_company(train, train.case_ids, None)
    accuracy, handed_over = score(judge(program, test, test.case_ids[:600], None).values())
    assert accuracy >= 0.8 and handed_over >= 0.1


def test_a_written_change_stops_the_program_at_the_first_read(test, compiled):
    executor = ProgramExecutor(*compiled)
    case_id = test.case_ids[600]
    outcome = executor.attempt(case_id, test.environment(case_id))
    assert outcome.trace.decision is None
    assert [b.kind for b in outcome.broken] == ["document"]
    assert len(outcome.trace.calls) == 1
