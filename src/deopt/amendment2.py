"""Amendment 2: audit budget and reference quality (1d), probation (1e), harder changes (1f).

Every prediction of the protocol is evaluated here, with its interval and its verdict.
"""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import beta

from deopt.experiment import CHANGE, measure, prepare
from deopt.runtime import Config, Policy, holdout_misses, run, upper_bound
from deopt.world import SECOND_CHANGE

OUT = Path("results")
BASE = Config(tolerated_disagreement=0.02, run_length=1_000)
COMPILED = Policy("compiled", guards=False, probe=False)

RATES = (0.01, 0.02, 0.05, 0.10, 0.20)
ERRORS = (0.0, 0.01, 0.03, 0.05)
TOLERANCES = (
    Policy("fixed", audit="uniform"),
    Policy("qualified", audit="uniform", qualified_tolerance=True),
)
RESPONSES = (
    COMPILED,
    Policy("rebuild", audit="uniform"),
    Policy("probation_20", audit="uniform", probation_rate=0.2),
    Policy("probation_50", audit="uniform", probation_rate=0.5),
    Policy("probation_100", audit="uniform", probation_rate=1.0),
)
REBUILDS = (
    COMPILED,
    Policy("window", audit="uniform", detector="window"),
    Policy("audit", audit="uniform"),
    Policy("audit_recent", audit="uniform", recent_traces=True),
)


def play_1d(scenario: str, error: float, seed: int) -> list[dict]:
    s = prepare(scenario, seed, error)
    misses = holdout_misses(s.history.frame, s.traces, document=0)
    measured = upper_bound(misses.sum(), len(misses))
    rows = []
    for policy, rate in [(COMPILED, 0.0), *product(TOLERANCES, RATES)]:
        tolerance = measured if policy.qualified_tolerance else BASE.tolerated_disagreement
        config = replace(BASE, audit_rate=rate)
        out = run(
            s.stream, s.reference, s.program, policy, s.history.euros, seed, config, tolerance
        )
        row = {"scenario": scenario, "reference_error": error, "audit_rate": rate}
        row |= {"policy": policy.name, "seed": seed, "first_tolerance": tolerance}
        # Share of the last 1,000 invoices still handled by the reference.
        row["reference_share_end"] = out.reference_calls[-1_000:].mean()
        if scenario == "stable":
            row["false_alarm"] = float(len(out.alarms) > 0)
        rows.append(row | measure(s.stream, out))
    return rows


def play_policies(scenario: str, policies: tuple[Policy, ...], seed: int) -> list[dict]:
    s = prepare(scenario, seed)
    rows = []
    for policy in policies:
        out = run(s.stream, s.reference, s.program, policy, s.history.euros, seed, BASE)
        alarms = [i for i, _ in out.alarms]
        row = {"scenario": scenario, "policy": policy.name, "seed": seed}
        if scenario in SECOND_CHANGE:
            second = CHANGE + SECOND_CHANGE[scenario]
            row["alarm_between"] = float(any(CHANGE <= i < second for i in alarms))
            row["alarm_after_second"] = float(any(i >= second for i in alarms))
        rows.append(row | measure(s.stream, out))
    return rows


def play_all(play, jobs: list[tuple]) -> pd.DataFrame:
    with ProcessPoolExecutor() as pool:
        return pd.DataFrame(
            [row for part in pool.map(play, *zip(*jobs, strict=True)) for row in part]
        )


class Resampler:
    """Paired bootstrap: `mean` returns the estimate followed by its value in each resample.

    All means share the same resampled seeds, so any arithmetic between them stays paired.
    """

    def __init__(self, runs: pd.DataFrame, resamples: int = 10_000):
        self._runs = runs.sort_values("seed")
        self._seeds = runs["seed"].nunique()
        rng = np.random.default_rng(0)
        weights = rng.multinomial(self._seeds, np.full(self._seeds, 1 / self._seeds), resamples)
        self._weights = np.vstack([np.ones(self._seeds), weights]) / self._seeds

    def select(self, column: str, **where) -> np.ndarray:
        keep = np.ones(len(self._runs), dtype=bool)
        for key, value in where.items():
            keep &= (self._runs[key] == value).to_numpy()
        values = self._runs.loc[keep, column].to_numpy(float)
        if len(values) != self._seeds:
            raise ValueError(f"expected one run per seed for {where}, got {len(values)}")
        return values

    def mean(self, column: str, **where) -> np.ndarray:
        return self._weights @ self.select(column, **where)

    def reduction(self, policy: str, **where) -> np.ndarray:
        """Fraction of the euros lost by the unchecked program that `policy` saves."""
        unchecked = {**where, "policy": "compiled"}
        if "audit_rate" in where:
            unchecked["audit_rate"] = 0.0
        lost = self.mean("euros_wrongly_paid", policy=policy, **where)
        return 1 - lost / self.mean("euros_wrongly_paid", **unchecked)


def interval(samples: np.ndarray) -> tuple[float, float, float]:
    low, high = np.percentile(samples[1:], [2.5, 97.5])
    return float(samples[0]), float(low), float(high)


def share(hits: np.ndarray) -> tuple[float, float, float]:
    """A proportion of streams with its two-sided Clopper-Pearson interval."""
    k, n = int(hits.sum()), len(hits)
    low = beta.ppf(0.025, k, n - k + 1) if k else 0.0
    high = beta.ppf(0.975, k + 1, n - k) if k < n else 1.0
    return k / n, float(low), float(high)


def check(name: str, quantity: str, values: tuple, sign: str, threshold: float) -> dict:
    """Verdict rule of the protocol: undecided whenever the interval contains the threshold."""
    estimate, low, high = values
    if sign == ">":
        holds, fails = low >= threshold, high < threshold
    else:
        holds, fails = high <= threshold, low > threshold
    verdict = "confirmed" if holds else "rejected" if fails else "undecided"
    return {
        "prediction": name,
        "quantity": quantity,
        "estimate": estimate,
        "low": low,
        "high": high,
        "expected": f"{sign} {threshold:g}",
        "verdict": verdict,
    }


def predictions_1d(runs: pd.DataFrame) -> list[dict]:
    b = Resampler(runs)
    rows = []

    def false_alarms(policy, error, rate):
        cell = {"policy": policy, "reference_error": error, "audit_rate": rate}
        return share(b.select("alarms", scenario="stable", **cell) > 0)

    for error, sign, limit in ((0.05, ">", 0.8), (0.0, "<", 0.1), (0.01, "<", 0.1)):
        values = false_alarms("fixed", error, 0.05)
        rows.append(check("D1", f"false alarms, reference error {error:g}", values, sign, limit))
    cells = {(e, r): false_alarms("qualified", e, r) for e, r in product(ERRORS, RATES)}
    error, rate = max(cells, key=cells.get)
    worst = f"false alarms, worst cell (error {error:g}, audits {rate:g})"
    rows.append(check("D2", worst, cells[error, rate], "<", 0.1))

    def reduction(policy, scenario, rate):
        return b.reduction(policy, scenario=scenario, reference_error=0.01, audit_rate=rate)

    for scenario, limit in (("oral", 0.05), ("exemption", 0.10)):
        cost = reduction("fixed", scenario, 0.05) - reduction("qualified", scenario, 0.05)
        rows.append(check("D3", f"reduction given up, {scenario}", interval(cost), "<", limit))
    at = {rate: reduction("fixed", "oral", rate) for rate in RATES}
    rows.append(check("D4", "reduction, oral, 1% audits", interval(at[0.01]), "<", 0.7))
    rows.append(check("D4", "reduction, oral, 5% audits", interval(at[0.05]), ">", 0.85))
    gain = interval(at[0.20] - at[0.05])
    rows.append(check("D4", "gain from 5% to 20% audits, oral", gain, "<", 0.08))
    low = interval(reduction("fixed", "exemption", 0.01))
    rows.append(check("D4", "reduction, exemption, 1% audits", low, "<", 0.3))
    cell = {"scenario": "oral", "reference_error": 0.05, "audit_rate": 0.05}
    used = interval(b.mean("reference_share", policy="qualified", **cell))
    rows.append(check("D5", "reference share, oral, error 0.05", used, ">", 0.3))
    return rows


def predictions_1e(runs: pd.DataFrame) -> list[dict]:
    b = Resampler(runs)
    n = 12_000
    variants = ("probation_20", "probation_50", "probation_100")

    def calls(policy, scenario):
        return n * b.mean("reference_share", policy=policy, scenario=scenario)

    def lost(policy, scenario):
        return b.mean("euros_wrongly_paid", policy=policy, scenario=scenario)

    def needless(policy):
        return share(b.select("alarm_after", policy=policy, scenario="reworded"))

    rows = [check("E1", "needless rebuilds, rebuild", needless("rebuild"), ">", 0.9)]
    saved, extra = {}, {}
    for p in variants:
        saved[p] = calls("rebuild", "reworded") - calls(p, "reworded")
        extra[p] = lost(p, "announced") - lost("rebuild", "announced")
        rows.append(check("E1", f"needless rebuilds, {p}", needless(p), "<", 0.1))
        rows.append(check("E1", f"calls saved on reworded, {p}", interval(saved[p]), ">", 150))
    label = "extra euros lost on announced, "
    rows.append(check("E2", label + "probation_20", interval(extra["probation_20"]), ">", 50e3))
    rows.append(check("E2", label + "probation_20", interval(extra["probation_20"]), "<", 250e3))
    rows.append(check("E2", label + "probation_100", interval(extra["probation_100"]), ">", -15e3))
    rows.append(check("E2", label + "probation_100", interval(extra["probation_100"]), "<", 15e3))
    cost = (
        extra["probation_20"] + calls("probation_20", "announced") - calls("rebuild", "announced")
    )
    even = interval(cost / (cost + saved["probation_20"]))
    rows.append(check("E3", "break-even harmless share, probation_20, 1 EUR/call", even, ">", 0.99))
    late = lost("probation_100", "announced_late") - lost("probation_20", "announced_late")
    label = "extra euros lost on announced_late, probation_100 over probation_20"
    rows.append(check("E4", label, interval(late), ">", 100e3))
    return rows


def predictions_1f(runs: pd.DataFrame) -> list[dict]:
    b = Resampler(runs)

    def used(policy, scenario):
        return b.mean("reference_share", policy=policy, scenario=scenario)

    def reduction(policy, scenario):
        return b.reduction(policy, scenario=scenario)

    def alarmed(column):
        return share(b.select(column, policy="audit", scenario="double"))

    gradual = interval(reduction("audit", "gradual"))
    spared = interval(used("audit", "gradual") - used("audit_recent", "gradual"))
    given_up = interval(reduction("audit", "gradual") - reduction("audit_recent", "gradual"))
    close = interval(used("audit", "double_close") - used("audit_recent", "double_close"))
    return [
        check("F1", "reduction, gradual", gradual, ">", 0.7),
        check("F1", "reference share, gradual", interval(used("audit", "gradual")), ">", 0.2),
        check("F2", "reference share spared by recent traces, gradual", spared, ">", 0.05),
        check("F2", "reduction given up by recent traces, gradual", given_up, "<", 0.05),
        check("F3", "alarm between the changes, double", alarmed("alarm_between"), ">", 0.95),
        check("F3", "alarm after the second, double", alarmed("alarm_after_second"), ">", 0.8),
        check("F3", "reduction, double", interval(reduction("audit", "double")), ">", 0.8),
        check(
            "F4", "reduction, double_close", interval(reduction("audit", "double_close")), ">", 0.75
        ),
        check("F4", "reference share spared by recent traces, double_close", close, ">", 0.0),
    ]


def summarise(runs: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    """Mean of every measure per cell, with the 95% interval of the loss reduction."""
    b = Resampler(runs)
    table = runs.drop(columns=["seed", "euros_total"]).groupby(keys, sort=False).mean()
    table = table.reset_index()
    for i, row in table.iterrows():
        cell = {k: row[k] for k in keys if k != "policy"}
        if row["policy"] == "compiled" or row["scenario"] in ("stable", "reworded"):
            continue
        values = interval(b.reduction(row["policy"], **cell))
        table.loc[i, ["reduction", "reduction_low", "reduction_high"]] = values
    return table


STUDIES = {
    "1d": (
        play_1d,
        list(product(("stable", "oral", "exemption"), ERRORS, range(2_000, 2_040))),
        ["scenario", "reference_error", "audit_rate", "policy"],
        predictions_1d,
    ),
    "1e": (
        play_policies,
        list(
            product(("reworded", "announced", "announced_late"), [RESPONSES], range(2_100, 2_200))
        ),
        ["scenario", "policy"],
        predictions_1e,
    ),
    "1f": (
        play_policies,
        list(product(("gradual", "double", "double_close"), [REBUILDS], range(2_200, 2_300))),
        ["scenario", "policy"],
        predictions_1f,
    ),
}


def report(name: str, runs: pd.DataFrame) -> pd.DataFrame:
    """Write the summary and the verdicts of one study; return the verdicts."""
    _, _, keys, evaluate = STUDIES[name]
    summarise(runs, keys).to_csv(OUT / f"study{name}_summary.csv", index=False, float_format="%.6g")
    verdicts = pd.DataFrame(evaluate(runs))
    verdicts.to_csv(OUT / f"study{name}_predictions.csv", index=False, float_format="%.6g")
    return verdicts


def main() -> None:
    for name, (play, jobs, _, _) in STUDIES.items():
        print(report(name, play_all(play, jobs)).to_string(index=False, float_format="%.4g"), "\n")


if __name__ == "__main__":
    main()
