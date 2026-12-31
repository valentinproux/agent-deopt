from deopt.erp import load
from deopt.erp.baseline import keyword_nature, score, text_of, usual_decision
from deopt.erp.truth import NATURES


def test_keywords_help_but_do_not_solve_the_task():
    company = load(0, 1_000)
    cases = list(company.case_ids)
    guesses = [keyword_nature(text_of(company, case)) for case in cases]
    nature, decision = score(company, cases, guesses)
    assert 1 / len(NATURES) < nature < 0.65
    assert decision < 0.85


def test_fields_alone_do_not_solve_the_task():
    company = load(0, 4_000)
    train, test = company.case_ids[:2_000], company.case_ids[2_000:]
    guesses = usual_decision(company, train, test, keywords=False)
    actions = [company.truth[case].decision.action for case in test]
    assert sum(a == guess for a, guess in zip(actions, guesses, strict=True)) / len(test) < 0.88


def test_the_true_nature_gives_the_true_decision():
    company = load(0, 200)
    cases = list(company.case_ids)
    assert score(company, cases, [company.truth[case].nature for case in cases]) == (1.0, 1.0)
