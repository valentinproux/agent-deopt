"""Amendment 3 (1g): are audits better than simply rebuilding on a schedule?

Schedules spend exactly the reference calls that audits spent on the same stream.
"""

from __future__ import annotations

from itertools import product

import numpy as np
import pandas as pd

from deopt.amendment2 import BASE, COMPILED, OUT, Resampler, check, interval, play_all, share
from deopt.experiment import Setup, prepare
from deopt.program import Program
from deopt.runtime import Outcome, Policy, run
from deopt.world import PAY

SEEDS = range(3_000, 3_040)
CHANGES = (2_000, 4_000, 8_000)
PERIODS = (1_000, 2_000, 3_000, 6_000)
POLICIES = (
    COMPILED,
    Policy("audit", audit="uniform"),
    Policy("audit_eur", audit="amount"),
    Policy("mixed", audit="mixed"),
    Policy("five_alike", audit="uniform", detector="alike"),
)


def run_schedule(s: Setup, every: int, first: int, calls: int) -> Outcome:
    """Every `every` invoices, let the reference decide a block and learn the next program on it."""
    n = len(s.stream.truth)
    out = Outcome(s.program.run(s.stream.frame), np.zeros(n, dtype=bool))
    starts = range(first, n, every)
    size = min(round(calls / len(starts)), every)
    for start in starts:
        stop = min(start + size, n)
        labels = s.reference[start:stop]
        out.decisions[start:stop] = labels
        out.reference_calls[start:stop] = True
        out.alarms.append((start, "schedule"))
        if stop < n:
            frame = s.stream.frame.iloc[start:stop]
            out.decisions[stop:] = Program(frame, labels, 0).run(s.stream.frame.iloc[stop:])
    return out


def play(scenario: str, change: int, seed: int) -> list[dict]:
    s = prepare(scenario, seed, change=change)
    outcomes = {
        p.name: run(s.stream, s.reference, s.program, p, s.history.euros, seed, BASE)
        for p in POLICIES
    }
    budget = int(outcomes["audit"].reference_calls.sum())
    luck = np.random.default_rng([seed, 4]).random()
    for every in PERIODS:
        outcomes[f"every_{every}"] = run_schedule(s, every, int(luck * every), budget)
    rows = []
    for name, out in outcomes.items():
        against = (out.decisions == PAY) & (s.stream.truth != PAY)
        rows.append(
            {
                "scenario": scenario,
                "change": change,
                "policy": name,
                "seed": seed,
                "euros_against_rule": s.stream.euros[against].sum(),
                "error_rate": (out.decisions != s.stream.truth).mean(),
                "reference_calls": out.reference_calls.sum(),
                "early_alarm": any(i < change for i, _ in out.alarms),
                "alarms": len(out.alarms),
            }
        )
    return rows


class Comparison:
    """Exposure and reductions of one set of runs, averaged over the change times."""

    def __init__(self, runs: pd.DataFrame):
        self.resampler = Resampler(runs)

    def exposure(self, policy: str, scenario: str, changes=CHANGES) -> np.ndarray:
        cells = [
            self.resampler.mean("euros_against_rule", policy=policy, scenario=scenario, change=c)
            for c in changes
        ]
        return np.mean(cells, axis=0)

    def reduction(self, policy: str, scenario: str, changes=CHANGES) -> np.ndarray:
        unchecked = self.exposure("compiled", scenario, changes)
        return 1 - self.exposure(policy, scenario, changes) / unchecked

    def worst(self, policy: str) -> np.ndarray:
        return np.minimum(self.reduction(policy, "oral"), self.reduction(policy, "exemption"))


def predictions(runs: pd.DataFrame) -> pd.DataFrame:
    c = Comparison(runs)
    schedules = [f"every_{n}" for n in PERIODS]
    rows = []
    for name in schedules:
        gap = c.exposure(name, "oral") - c.exposure("audit", "oral")
        rows.append(check("G1", f"extra exposure on oral, {name}", interval(gap), ">", 0))
    best = max(schedules, key=lambda p: c.reduction(p, "exemption")[0])
    gap = c.reduction("audit", "exemption") - c.reduction(best, "exemption")
    rows.append(check("G2", f"reduction behind audit, exemption, {best}", interval(gap), "<", 0.1))
    stable = {"scenario": "stable", "change": CHANGES[0]}
    b = c.resampler
    ratio = b.mean("error_rate", policy="every_2000", **stable)
    ratio = ratio / b.mean("error_rate", policy="audit", **stable)
    rows.append(check("G3", "error rate over audit's, stable, every_2000", interval(ratio), ">", 2))
    gap = c.exposure("five_alike", "exemption") - c.exposure("audit", "exemption")
    rows.append(check("G4", "extra exposure on exemption, five_alike", interval(gap), "<", 0))
    hits = b.select("alarms", policy="five_alike", **stable) > 0
    rows.append(check("G4", "streams with a false alarm, five_alike", share(hits), ">", 0.1))
    gain = interval(c.worst("mixed") - c.worst("audit_eur"))
    rows.append(check("G5", "worst-case reduction, mixed over audit_eur", gain, ">", 0.1))
    gain = interval(c.worst("mixed") - c.worst("audit"))
    rows.append(check("G5", "worst-case reduction, mixed over audit", gain, "<", 0))
    return pd.DataFrame(rows)


def summarise(runs: pd.DataFrame) -> pd.DataFrame:
    """One row per scenario, change time and policy; `change` is "all" for the average."""
    c = Comparison(runs)
    measures = runs.drop(columns="seed")
    table = measures.groupby(["scenario", "change", "policy"], sort=False).mean().reset_index()
    pooled = measures.drop(columns="change").groupby(["scenario", "policy"], sort=False).mean()
    pooled = pooled.reset_index()
    pooled.insert(1, "change", "all")
    table = pd.concat([table, pooled], ignore_index=True)
    for i, row in table.iterrows():
        if row["scenario"] == "stable" or row["policy"] == "compiled":
            continue
        changes = CHANGES if row["change"] == "all" else (row["change"],)
        values = interval(c.reduction(row["policy"], row["scenario"], changes))
        table.loc[i, ["reduction", "reduction_low", "reduction_high"]] = values
    return table


def main() -> None:
    # Nothing changes in `stable`, so one change time is enough.
    jobs = [("stable", CHANGES[0], seed) for seed in SEEDS]
    jobs += list(product(("oral", "exemption"), CHANGES, SEEDS))
    runs = play_all(play, jobs)
    summarise(runs).to_csv(OUT / "study1g_summary.csv", index=False, float_format="%.6g")
    table = predictions(runs)
    table.to_csv(OUT / "study1g_predictions.csv", index=False, float_format="%.6g")
    print(table.to_string(index=False, float_format="%.4g"))


if __name__ == "__main__":
    main()
