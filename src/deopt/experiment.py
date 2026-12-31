"""Study 1: every policy on every scenario, same streams, same reference slips."""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd

from deopt.program import Program
from deopt.runtime import POLICIES, Config, run
from deopt.world import PAY, SCENARIOS, make_stream, reference_decisions

CHANGE = 4_000


def one_seed(
    scenario: str, seed: int, policies=POLICIES, config: Config | None = None
) -> list[dict]:
    history = make_stream("stable", 100_000 + seed, n=2_000)
    traces = reference_decisions(history.truth, 100_000 + seed)
    program = Program(history.frame, traces, document=0)
    stream = make_stream(scenario, seed, change=CHANGE)
    reference = reference_decisions(stream.truth, seed)
    rows = []
    for policy in policies:
        outcome = run(stream, reference, program, policy, history.euros, seed, config)
        after = np.arange(len(stream.truth)) >= CHANGE
        wrong_pay = (outcome.decisions == PAY) & (stream.truth != PAY)
        alarms = [i for i, _ in outcome.alarms]
        first = next((i for i in alarms if i >= CHANGE), None)
        rows.append(
            {
                "scenario": scenario,
                "policy": policy.name,
                "seed": seed,
                "euros_wrongly_paid": stream.euros[after & wrong_pay].sum(),
                "euros_total": stream.euros[after].sum(),
                "error_rate": (outcome.decisions != stream.truth)[after].mean(),
                "reference_share": outcome.reference_calls.mean(),
                "early_alarm": any(i < CHANGE for i in alarms),
                "alarm_after": first is not None,
                "delay": np.nan if first is None else first - CHANGE,
                "alarms": len(alarms),
            }
        )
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
