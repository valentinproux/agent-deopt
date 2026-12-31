"""Amendment 4: corrected comparisons (a, b), limits (c) and a change during a rebuild (d)."""

from __future__ import annotations

from itertools import product

import numpy as np
import pandas as pd

from deopt.amendment1 import NULL, RATES, RUN_LENGTH
from deopt.amendment2 import (
    BASE,
    COMPILED,
    OUT,
    Resampler,
    check,
    interval,
    play_all,
    play_policies,
)
from deopt.experiment import CHANGE, measure, prepare
from deopt.monitor import BernoulliCusum, EDetector, WindowDetector
from deopt.program import Program
from deopt.runtime import SEGMENTS, Config, Policy, run
from deopt.world import PAY

SEEDS = range(4_000, 4_040)
AUDIT = Policy("audit", audit="uniform")
PROBES = Policy("probes")
SETTINGS = {"written_before": Config(), "chosen_after": BASE}
THRESHOLDS = (9_000, 8_000, 7_000, 5_000)
HORIZONS = (1_000, 2_000, 4_000, 8_000)
REBUILDS = (
    AUDIT,
    Policy("fresh_test", audit="uniform", fresh_test=True),
    Policy("resume_audit", audit="uniform", resume_audit=True),
)
CHANGED_AT = (360, 390)  # trace of the rebuild at which the rule changes, out of 400


# (b) Detectors alone.


def detector(kind: str, threshold: float):
    if kind == "window":
        return WindowDetector(50, threshold)
    if kind == "cusum":
        return BernoulliCusum(NULL, 0.10, threshold)
    return EDetector(NULL, threshold)


def calibrate(kind: str, highest: float, paths: int = 1_000) -> tuple[float, float]:
    """Smallest threshold whose mean time to a false alarm reaches the target.

    Each path runs until the highest threshold. Its running maximum then gives the alarm time
    of every lower one, so a fine grid costs a single simulation.
    """
    rng = np.random.default_rng(10)
    grid = np.linspace(highest / 1_000, highest, 1_000)
    times = np.zeros(len(grid))
    for _ in range(paths):
        one, peaks = detector(kind, highest), []
        alarm = False
        while not alarm:
            alarm = one.update(float(rng.random() < NULL))
            peaks.append(max(one.value, peaks[-1] if peaks else 0.0))
        times += np.searchsorted(peaks, grid) + 1
    times /= paths
    if times[-1] < RUN_LENGTH:
        raise ValueError(f"{kind}: {highest} is too low to reach the target")
    k = int(np.argmax(times >= RUN_LENGTH))
    return float(grid[k]), float(times[k])


def delays(thresholds: dict[str, float], rate: float, warm: int, paths: int) -> pd.DataFrame:
    """Audits to the alarm after `warm` normal ones, every detector on the same sequences."""
    rng = np.random.default_rng([11, warm, int(rate * 1_000)])
    rows = []
    while len(rows) < paths:
        detectors = {name: detector(name.split("_")[0], t) for name, t in thresholds.items()}
        early = False
        for z in rng.random(warm) < NULL:
            for one in detectors.values():
                early |= one.update(float(z))
        if early:
            continue
        found: dict[str, int] = {}
        step = 0
        while len(found) < len(detectors):
            step += 1
            z = float(rng.random() < rate)
            for name, one in detectors.items():
                if name not in found and one.update(z):
                    found[name] = step
        rows.append(found)
    return pd.DataFrame(rows)


def study_detectors(paths: int = 1_000) -> tuple[pd.DataFrame, list[dict]]:
    # The window only takes a few values: 0.061 (more than 3 in 50) is the published setting.
    thresholds = {
        "window": 0.061,
        "cusum": calibrate("cusum", 4.0)[0],
        "e": calibrate("e", 1_000)[0],
        "e_guaranteed": float(RUN_LENGTH),
    }
    rows, verdicts = [], []
    for warm, rate in product((0, 200), RATES):
        times = delays(thresholds, rate, warm, paths)
        for name in thresholds:
            rows.append(
                {
                    "normal_audits_before": warm,
                    "disagreement_rate": rate,
                    "detector": name,
                    "threshold": thresholds[name],
                    "mean_delay": times[name].mean(),
                    "standard_error": times[name].std() / paths**0.5,
                }
            )
        if warm and rate in (0.15, 0.30):
            b = Resampler(times.assign(seed=times.index), resamples=2_000)
            ratio = interval(b.mean("window") / b.mean("e"))
            label = f"window over e-detector delay, rate {rate:g}"
            verdicts.append(check("W1", label, ratio, ">", 0.85))
            verdicts.append(check("W1", label, ratio, "<", 1.15))
    return pd.DataFrame(rows), verdicts


# (a) Segments, summed.


def predictions_segments(runs: pd.DataFrame) -> list[dict]:
    b = Resampler(runs)

    def gain(scenario):
        parts = [b.reduction(p, scenario=scenario) for p in ("segments", "audit")]
        return interval(parts[0] - parts[1])

    return [
        check("S1", "reduction gained by segments, oral", gain("oral"), ">", -0.05),
        check("S1", "reduction gained by segments, exemption", gain("exemption"), ">", 0),
    ]


# (c) Small changes and horizons.


def play_threshold(threshold: int, seed: int) -> list[dict]:
    s = prepare("oral", seed, threshold=threshold)
    plays = [("compiled", COMPILED, BASE)] + [(k, AUDIT, c) for k, c in SETTINGS.items()]
    rows = []
    for name, policy, config in plays:
        out = run(s.stream, s.reference, s.program, policy, s.history.euros, seed, config)
        against = s.stream.euros * ((out.decisions == PAY) & (s.stream.truth != PAY))
        rows += [
            {
                "threshold": threshold,
                "horizon": h,
                "policy": name,
                "seed": seed,
                "euros_wrongly_paid": against[CHANGE : CHANGE + h].sum(),
                "detected": any(CHANGE <= i < CHANGE + h for i, _ in out.alarms),
            }
            for h in HORIZONS
        ]
    return rows


def summarise_thresholds(runs: pd.DataFrame) -> pd.DataFrame:
    b = Resampler(runs)
    keys = ["threshold", "horizon", "policy"]
    table = runs.drop(columns="seed").groupby(keys, sort=False).mean().reset_index()
    for i, row in table[table["policy"] != "compiled"].iterrows():
        cell = {"threshold": row["threshold"], "horizon": row["horizon"]}
        values = interval(b.reduction(row["policy"], **cell))
        table.loc[i, ["reduction", "reduction_low", "reduction_high"]] = values
    return table


def predictions_thresholds(runs: pd.DataFrame) -> list[dict]:
    b = Resampler(runs)

    def cut(policy, threshold, horizon):
        return interval(b.reduction(policy, threshold=threshold, horizon=horizon))

    after, before = "chosen_after", "written_before"
    return [
        check("T1", f"reduction at 9,000, {after}", cut(after, 9_000, 8_000), "<", 0.4),
        check("T1", f"reduction at 9,000, {before}", cut(before, 9_000, 8_000), "<", 0.1),
        check("T2", f"reduction at horizon 1,000, {after}", cut(after, 5_000, 1_000), "<", 0.7),
        check("T2", f"reduction at horizon 8,000, {after}", cut(after, 5_000, 8_000), ">", 0.85),
    ]


# (d) The rule changes while the program is being rebuilt.


def play_rebuild(changed_at: int | None, seed: int) -> list[dict]:
    """`changed_at` None is the control: the document is reworded and the rule stays."""
    if changed_at is None:
        s = prepare("reworded", seed)
    else:
        s = prepare("announced_late", seed, late_by=changed_at)
    rows = []
    for policy in REBUILDS:
        out = run(s.stream, s.reference, s.program, policy, s.history.euros, seed, BASE)
        row = {"changed_at": changed_at or 0, "policy": policy.name, "seed": seed}
        rows.append(row | measure(s.stream, out))
    return rows


def first_program_error(changed_at: int, seed: int) -> dict:
    """Error of the unprotected rebuild on the 4,000 invoices that follow it."""
    s = prepare("announced_late", seed, late_by=changed_at)
    # Without audits, nothing but the document can start the rebuild.
    out = run(s.stream, s.reference, s.program, PROBES, s.history.euros, seed, BASE)
    start = next(i for i, kind in out.alarms if kind == "document")
    stop = start + int(np.argmin(out.reference_calls[start:]))
    labels = s.reference[start:stop]
    program = Program(s.stream.frame.iloc[start:stop], labels, document=1)
    after = slice(stop, stop + 4_000)
    wrong = program.run(s.stream.frame.iloc[after]) != s.stream.truth[after]
    return {"changed_at": changed_at, "seed": seed, "traces": stop - start, "error": wrong.mean()}


def predictions_rebuild(runs: pd.DataFrame, errors: pd.DataFrame) -> list[dict]:
    b = Resampler(runs)
    first = interval(Resampler(errors).mean("error", changed_at=360))
    rows = [check("R1", "error of the first rebuilt program, change at 360", first, ">", 0.05)]

    def cut(policy, changed_at):
        exposed = [
            b.mean("euros_wrongly_paid", policy=p, changed_at=changed_at) for p in (policy, "audit")
        ]
        return interval(1 - exposed[0] / exposed[1])

    def extra_calls(policy):
        used = [b.mean("reference_share", policy=p, changed_at=0) for p in (policy, "audit")]
        return interval(12_000 * (used[0] - used[1]))

    fresh, resume = "fresh_test", "resume_audit"
    label = "exposure cut, {}, change at {}"
    rows += [
        check("R2", label.format(fresh, 360), cut(fresh, 360), ">", 0.5),
        check("R2", label.format(fresh, 390), cut(fresh, 390), "<", 0.25),
        check("R3", label.format(resume, 360), cut(resume, 360), ">", 0.7),
        check("R3", label.format(resume, 390), cut(resume, 390), ">", 0.7),
        check("R4", f"extra calls, no rule change, {fresh}", extra_calls(fresh), "<", 50),
        check("R4", f"extra calls, no rule change, {resume}", extra_calls(resume), "<", 250),
    ]
    return rows


def main() -> None:
    verdicts = []

    def save(table: pd.DataFrame, name: str) -> None:
        table.to_csv(OUT / f"study4{name}_summary.csv", index=False, float_format="%.6g")

    policies = (COMPILED, AUDIT, SEGMENTS)
    scenarios = ("stable", "oral", "exemption")
    runs = play_all(play_policies, list(product(scenarios, [policies], SEEDS)))
    table = runs.drop(columns=["seed", "euros_total"]).groupby(["scenario", "policy"], sort=False)
    save(table.mean().reset_index(), "a")
    verdicts += predictions_segments(runs)

    table, checks = study_detectors()
    save(table, "b")
    verdicts += checks

    runs = play_all(play_threshold, list(product(THRESHOLDS, SEEDS)))
    save(summarise_thresholds(runs), "c")
    verdicts += predictions_thresholds(runs)

    runs = play_all(play_rebuild, list(product((None, *CHANGED_AT), SEEDS)))
    errors = pd.DataFrame([first_program_error(c, seed) for c, seed in product(CHANGED_AT, SEEDS)])
    table = runs.drop(columns=["seed", "euros_total"]).groupby(["changed_at", "policy"], sort=False)
    first = errors.groupby("changed_at")["error"].mean().rename("first_program_error")
    save(table.mean().reset_index().merge(first, on="changed_at", how="left"), "d")
    verdicts += predictions_rebuild(runs, errors)

    table = pd.DataFrame(verdicts)
    table.to_csv(OUT / "study4_predictions.csv", index=False, float_format="%.6g")
    print(table.to_string(index=False, float_format="%.4g"))


if __name__ == "__main__":
    main()
