"""Study 1: every policy on every scenario, same streams, same reference slips."""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd

from deopt.program import Program
from deopt.runtime import POLICIES, Config, Outcome, run
from deopt.world import PAY, SCENARIOS, Stream, make_stream, reference_decisions

CHANGE = 4_000


@dataclass
class Setup:
    """Everything the policies of one seed share, so that they can be compared pairwise."""

    stream: Stream
    reference: np.ndarray
    history: Stream
    traces: np.ndarray
    program: Program


def prepare(scenario: str, seed: int, error: float = 0.01, change: int = CHANGE, **world) -> Setup:
    """`error` is the slip rate of the reference, in its past traces and on the stream.

    `world` holds further options of `make_stream`.
    """
    history = make_stream("stable", 100_000 + seed, n=2_000)
    traces = reference_decisions(history.truth, 100_000 + seed, error)
    stream = make_stream(scenario, seed, change=change, **world)
    reference = reference_decisions(stream.truth, seed, error)
    return Setup(stream, reference, history, traces, Program(history.frame, traces, document=0))


def measure(stream: Stream, outcome: Outcome) -> dict:
    after = np.arange(len(stream.truth)) >= CHANGE
    wrong_pay = (outcome.decisions == PAY) & (stream.truth != PAY)
    alarms = [i for i, _ in outcome.alarms]
    first = next((i for i in alarms if i >= CHANGE), None)
    return {
        "euros_wrongly_paid": stream.euros[after & wrong_pay].sum(),
        "euros_total": stream.euros[after].sum(),
        "error_rate": (outcome.decisions != stream.truth)[after].mean(),
        "reference_share": outcome.reference_calls.mean(),
        "early_alarm": any(i < CHANGE for i in alarms),
        "alarm_after": first is not None,
        "delay": np.nan if first is None else first - CHANGE,
        "alarms": len(alarms),
    }


def one_seed(
    scenario: str, seed: int, policies=POLICIES, config: Config | None = None
) -> list[dict]:
    s = prepare(scenario, seed)
    rows = []
    for policy in policies:
        outcome = run(s.stream, s.reference, s.program, policy, s.history.euros, seed, config)
        row = {"scenario": scenario, "policy": policy.name, "seed": seed}
        rows.append(row | measure(s.stream, outcome))
    return rows


def summarise(runs: pd.DataFrame) -> pd.DataFrame:
    grouped = runs.groupby(["scenario", "policy"], sort=False)
    table = grouped.agg(
        euros_wrongly_paid=("euros_wrongly_paid", "mean"),
        error_rate=("error_rate", "mean"),
        reference_share=("reference_share", "mean"),
        alarm_after=("alarm_after", "mean"),
        early_alarm=("early_alarm", "mean"),
        median_delay=("delay", "median"),
        alarms=("alarms", "mean"),
    )
    return table.reset_index()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=40)
    parser.add_argument("--out", type=Path, default=Path("results"))
    args = parser.parse_args()
    jobs = list(product(SCENARIOS, range(args.seeds)))
    with ProcessPoolExecutor() as pool:
        rows = [row for part in pool.map(one_seed, *zip(*jobs, strict=True)) for row in part]
    runs = pd.DataFrame(rows)
    args.out.mkdir(parents=True, exist_ok=True)
    runs.to_csv(args.out / "study1_runs.csv", index=False, float_format="%.6g")
    table = summarise(runs)
    table.to_csv(args.out / "study1_summary.csv", index=False, float_format="%.6g")
    print(table.to_string(index=False, float_format="%.4g"))


if __name__ == "__main__":
    main()
