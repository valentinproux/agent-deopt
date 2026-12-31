"""Amendment 5: set the run length from the number of audits planned, not once for all."""

from __future__ import annotations

from dataclasses import replace
from itertools import product

import pandas as pd

from deopt.amendment2 import (
    BASE,
    COMPILED,
    OUT,
    TOLERANCES,
    Resampler,
    check,
    interval,
    play_all,
    share,
)
from deopt.experiment import measure, prepare
from deopt.runtime import holdout_misses, run, upper_bound

ERRORS, RATES = (0.01, 0.05), (0.05, 0.20)
FALSE_ALARMS = 0.10  # accepted over the whole horizon
QUALIFIED = TOLERANCES[1]


def play(scenario: str, error: float, seed: int) -> list[dict]:
    s = prepare(scenario, seed, error)
    misses = holdout_misses(s.history.frame, s.traces, document=0)
    tolerance = upper_bound(misses.sum(), len(misses))
    n = len(s.stream.truth)
    plays = [("compiled", COMPILED, BASE)]
    for rate in RATES:
        config = replace(BASE, audit_rate=rate)
        plays.append(("fixed_1000", QUALIFIED, config))
        plays.append(("horizon", QUALIFIED, replace(config, run_length=rate * n / FALSE_ALARMS)))
    rows = []
    for name, policy, config in plays:
        out = run(
            s.stream, s.reference, s.program, policy, s.history.euros, seed, config, tolerance
        )
        row = {"scenario": scenario, "reference_error": error, "policy": name, "seed": seed}
        row["audit_rate"] = 0.0 if name == "compiled" else config.audit_rate
        row["alarmed"] = len(out.alarms) > 0
        rows.append(row | measure(s.stream, out))
    return rows


def predictions(runs: pd.DataFrame) -> list[dict]:
    rows = []
    stable = Resampler(runs[runs["scenario"] == "stable"])
    for error, rate in product(ERRORS, RATES):
        hits = stable.select("alarmed", policy="horizon", reference_error=error, audit_rate=rate)
        label = f"false alarms, reference error {error:g}, audits {rate:g}"
        rows.append(check("X1", label, share(hits), "<", FALSE_ALARMS))
    changed = Resampler(runs[runs["scenario"] != "stable"])
    for scenario, sign in (("oral", "<"), ("exemption", ">")):
        cell = {"scenario": scenario, "reference_error": 0.01, "audit_rate": 0.05}
        price = changed.reduction("fixed_1000", **cell) - changed.reduction("horizon", **cell)
        rows.append(check("X2", f"reduction given up, {scenario}", interval(price), sign, 0.1))
    return rows


def main() -> None:
    jobs = list(product(["stable"], ERRORS, range(4_100, 4_200)))
    jobs += product(["oral", "exemption"], ERRORS, range(4_100, 4_140))
    runs = play_all(play, jobs)
    keys = ["scenario", "reference_error", "audit_rate", "policy"]
    table = runs.drop(columns=["seed", "euros_total"]).groupby(keys, sort=False).mean()
    table.to_csv(OUT / "study5_summary.csv", float_format="%.6g")
    verdicts = pd.DataFrame(predictions(runs))
    verdicts.to_csv(OUT / "study5_predictions.csv", index=False, float_format="%.6g")
    print(verdicts.to_string(index=False, float_format="%.4g"))


if __name__ == "__main__":
    main()
