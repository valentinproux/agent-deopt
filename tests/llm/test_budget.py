import multiprocessing

import pytest

from deopt.llm.budget import Budget, BudgetExceededError


def test_reservation_counts_until_it_is_settled(tmp_path):
    budget = Budget(tmp_path / "budget.sqlite", cap_eur=1.0)
    reservation = budget.reserve("m", 0.8)
    assert budget.spent_eur() == pytest.approx(0.8)
    with pytest.raises(BudgetExceededError):
        budget.reserve("m", 0.3)
    budget.settle(reservation, 0.1)
    budget.reserve("m", 0.3)
    assert budget.spent_eur() == pytest.approx(0.4)


def test_spending_survives_a_restart(tmp_path):
    path = tmp_path / "budget.sqlite"
    Budget(path, cap_eur=1.0).reserve("m", 0.9)
    with pytest.raises(BudgetExceededError):
        Budget(path, cap_eur=1.0).reserve("m", 0.2)


def test_cap_can_be_reached_exactly_and_free_calls_still_pass(tmp_path):
    budget = Budget(tmp_path / "budget.sqlite", cap_eur=1.0)
    budget.reserve("m", 1.0)
    budget.reserve("local", 0.0)
    with pytest.raises(BudgetExceededError):
        budget.reserve("m", 0.000001)


@pytest.mark.parametrize("cap", [-1.0, 25.01, float("nan"), float("inf")])
def test_cap_cannot_leave_the_project_limit(tmp_path, cap):
    with pytest.raises(ValueError):
        Budget(tmp_path / "budget.sqlite", cap_eur=cap)


def spend(path, start, accepted):
    budget = Budget(path, cap_eur=1.0)
    start.wait()
    for _ in range(30):
        try:
            budget.reserve("m", 0.05)
        except BudgetExceededError:
            return
        with accepted.get_lock():
            accepted.value += 1


def test_processes_share_one_cap(tmp_path):
    path = tmp_path / "budget.sqlite"
    context = multiprocessing.get_context("spawn")
    start, accepted = context.Barrier(3), context.Value("i", 0)
    workers = [context.Process(target=spend, args=(path, start, accepted)) for _ in range(3)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(60)
        assert worker.exitcode == 0
    assert accepted.value == 20
    assert Budget(path, cap_eur=1.0).spent_eur() == pytest.approx(1.0)
