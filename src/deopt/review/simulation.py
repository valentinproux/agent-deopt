"""How many reviews before the alarm? A quick simulation, not a study.

`python -m deopt.review.simulation` runs the real queue on the synthetic stream of study 1, with a
limit lowered aloud from 10,000 to 5,000 euros. The person is simulated: right except for 2% of
slips. Two variants show what the queue protects against.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from functools import cache

import numpy as np

from deopt.program import Program
from deopt.review.queue import ReviewConfig, ReviewQueue
from deopt.world import ACTIONS, make_stream, reference_decisions

PERSON_ERROR = 0.02
WEAKNESS = 0.5  # how often the last two people below give in
CHANGE, LENGTH = 6_000, 30_000
PEOPLE = {
    "blind": "blind",
    "influenced": "sees the program first, follows it half of the time",
    "avoiding": "skips half of the invoices touched by the new rule",
}


@dataclass(frozen=True)
class Run:
    changed: float  # share of decisions the program gets wrong after the change
    false_alarm: bool
    reviews: int | None  # answers between the change and the alarm; None if it did not ring then
    invoices: int | None
    missing_rate: float


@cache
def _program() -> Program:
    history = make_stream("stable", 100_000, n=2_000)
    return Program(history.frame, reference_decisions(history.truth, 100_000), document=0)


def simulate(seed: int, rate: float = 0.05, person: str = "blind") -> Run:
    stream = make_stream("oral", seed, n=LENGTH, change=CHANGE)
    predicted = _program().run(stream.frame)
    rng = np.random.default_rng([seed, 11])
    queue = ReviewQueue(ReviewConfig(secret=f"simulation {seed}", rate=rate), clock=lambda: 0.0)
    position, answered_before = {}, 0
    for i in range(LENGTH):
        case_id = f"INV-{i + 1:05d}"
        if not queue.register(case_id):
            continue
        position[case_id] = i
        queue.record(case_id, ACTIONS[predicted[i]], {})
        slips, wrong_by, weak = rng.random(), int(rng.integers(1, 3)), rng.random() < WEAKNESS
        action = int(stream.truth[i])
        if person == "avoiding" and weak and action != predicted[i]:
            queue.skip(case_id, "ana", "hard case")
            continue
        if slips < PERSON_ERROR:
            action = (action + wrong_by) % 3
        if person == "influenced" and weak:
            action = predicted[i]
        queue.answer(case_id, "ana", ACTIONS[action], "simulated")
        answered_before += i < CHANGE
    status = queue.status()
    queue.close()
    rang = position[status.alarm.case_id] if status.alarm else None
    after = rang is not None and rang >= CHANGE
    return Run(
        changed=float((predicted[CHANGE:] != stream.truth[CHANGE:]).mean()),
        false_alarm=rang is not None and not after,
        reviews=status.alarm.reviews - answered_before if after else None,
        invoices=rang - CHANGE + 1 if after else None,
        missing_rate=status.missing_rate,
    )


def _wait(values: list[int | None], quantile: float) -> float:
    """A run without alarm counts as an endless wait, so that quantiles are not flattering."""
    return np.quantile([np.inf if v is None else v for v in values], quantile, method="higher")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=40)
    seeds = range(parser.parse_args().seeds)
    print(
        "| Person | Rate | Alarm after change | False alarm | Reviews: median | 9th decile", end=""
    )
    print(" | Invoices: median | Unanswered |\n|---|---|---|---|---|---|---|---|")
    for person, rate in [*((p, 0.05) for p in PEOPLE), ("blind", 0.02), ("blind", 0.01)]:
        runs = [simulate(seed, rate, person) for seed in seeds]
        fair = [run for run in runs if not run.false_alarm]
        reviews, invoices = [r.reviews for r in fair], [r.invoices for r in fair]
        print(
            f"| {PEOPLE[person]} | {rate:.0%} | {sum(r is not None for r in reviews)}/{len(runs)}"
            f" | {len(runs) - len(fair)}/{len(runs)} | {_wait(reviews, 0.5):.0f}"
            f" | {_wait(reviews, 0.9):.0f} | {_wait(invoices, 0.5):.0f}"
            f" | {np.mean([r.missing_rate for r in runs]):.1%} |"
        )
    print(f"\nWrong decisions after the change: {np.mean([r.changed for r in runs]):.1%}")


if __name__ == "__main__":
    main()
