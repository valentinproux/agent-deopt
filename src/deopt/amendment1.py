"""Amendment 1: detectors at equal false-alarm budget (1b), and one detector per segment (1c)."""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from functools import partial
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd

from deopt.experiment import one_seed, summarise
from deopt.monitor import BernoulliCusum, EDetector, WindowDetector
from deopt.runtime import POLICIES, Config, Policy
from deopt.world import SCENARIOS

NULL, RUN_LENGTH = 0.02, 1_000
# Published with the average of the segments, a threshold too strict by their number. Kept to
# reproduce the figures; amendment 4 has the corrected comparison.
SEGMENTS_AVERAGED = Policy("segments", audit="uniform", detector="segments_averaged")
RATES = (0.05, 0.08, 0.15, 0.30)
OUT = Path("results")


def make(kind: str, setting: float):
    if kind == "window":
        return WindowDetector(50, setting)
    if kind == "cusum":
        return BernoulliCusum(NULL, 0.10, setting)
    return EDetector(NULL, setting)


def mean_time(kind: str, setting: float, rate: float, repeats: int, seed: int) -> float:
    """Mean number of audits to an alarm; runs are cut at 20 times the target run length."""
    rng = np.random.default_rng([seed, int(rate * 1_000)])
    cap = 20 * RUN_LENGTH
    times = []
    for _ in range(repeats):
        detector = make(kind, setting)
        hits = rng.random(cap) < rate
        times.append(next((i for i, z in enumerate(hits, 1) if detector.update(float(z))), cap))
    return float(np.mean(times))


def calibrate(kind: str) -> tuple[float, float]:
    """Smallest setting on a grid whose false-alarm run length reaches the target."""
    grid = {
        "window": [k / 50 + 0.001 for k in range(1, 9)],
        "cusum": list(np.arange(1.0, 6.0, 0.1)),
        "e": list(np.geomspace(20, RUN_LENGTH, 25)),
    }[kind]
    for setting in grid:
        length = mean_time(kind, setting, NULL, 400, seed=0)
        if length >= RUN_LENGTH:
            return float(setting), length
    raise RuntimeError(f"no setting reaches the target for {kind}")


def study_1b() -> pd.DataFrame:
    rows = []
    settings = {kind: calibrate(kind)[0] for kind in ("window", "cusum", "e")}
    named = [(kind, kind, settings[kind]) for kind in settings]
    named.append(("e_guaranteed", "e", RUN_LENGTH))  # threshold given by theory, no simulation
    for name, kind, setting in named:
        row = {"detector": name, "setting": setting}
        row["false_alarm_run_length"] = mean_time(kind, setting, NULL, 1_000, seed=1)
        row |= {f"delay_{r}": mean_time(kind, setting, r, 1_000, seed=2) for r in RATES}
        rows.append(row)
    return pd.DataFrame(rows)


def study_1c() -> pd.DataFrame:
    keep = ("compiled", "probes", "window", "audit")
    policies = tuple(p for p in POLICIES if p.name in keep) + (SEGMENTS_AVERAGED,)
    config = Config(tolerated_disagreement=NULL, run_length=RUN_LENGTH)
    jobs = list(product(SCENARIOS, range(1_000, 1_040)))
    play = partial(one_seed, policies=policies, config=config)
    with ProcessPoolExecutor() as pool:
        rows = [row for part in pool.map(play, *zip(*jobs, strict=True)) for row in part]
    return summarise(pd.DataFrame(rows))


if __name__ == "__main__":
    for name, study in (("1b", study_1b), ("1c", study_1c)):
        table = study()
        table.to_csv(OUT / f"study{name}_summary.csv", index=False, float_format="%.6g")
        print(table.to_string(index=False, float_format="%.4g"), "\n")
