"""Figure for the README: euros wrongly paid over time when a rule changes without notice."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from deopt.program import Program
from deopt.runtime import POLICIES, Config, run
from deopt.world import PAY, make_stream, reference_decisions

CHANGE = 4_000
CONFIG = Config(tolerated_disagreement=0.02, run_length=1_000)
STYLE = {"probes": ("#B4532A", "Guards and probes only"), "audit": ("#1F5FA8", "With 5% audits")}


def cumulative_losses(scenario: str, seeds: range) -> dict[str, np.ndarray]:
    losses: dict[str, list[np.ndarray]] = {name: [] for name in STYLE}
    for seed in seeds:
        history = make_stream("stable", 100_000 + seed, n=2_000)
        traces = reference_decisions(history.truth, 100_000 + seed)
        program = Program(history.frame, traces, document=0)
        stream = make_stream(scenario, seed, change=CHANGE)
        reference = reference_decisions(stream.truth, seed)
        for policy in POLICIES:
            if policy.name in STYLE:
                out = run(stream, reference, program, policy, history.euros, seed, CONFIG)
                wrong = (out.decisions == PAY) & (stream.truth != PAY)
                losses[policy.name].append(np.cumsum(stream.euros * wrong))
    return {name: np.mean(runs, axis=0) for name, runs in losses.items()}


def main(path: Path = Path("results/silent_change.png")) -> None:
    losses = cumulative_losses("oral", range(1_000, 1_040))
    fig, ax = plt.subplots(figsize=(8, 4.2), dpi=160)
    for name, series in losses.items():
        colour, label = STYLE[name]
        ax.plot(series / 1e6, color=colour, linewidth=2)
        ax.annotate(
            f"{label}\n€{series[-1] / 1e6:.1f}M",
            (len(series), series[-1] / 1e6),
            xytext=(8, 0),
            textcoords="offset points",
            color=colour,
            va="center",
        )
    ax.axvline(CHANGE, color="#666666", linewidth=1, linestyle="--")
    ax.text(
        CHANGE - 120, ax.get_ylim()[1] * 0.92, "Rule changes,\nnobody writes it down", ha="right"
    )
    ax.set_xlim(0, len(series))
    ax.set_ylim(bottom=0)
    ax.set_xlabel("Invoices processed")
    ax.set_ylabel("Wrongly paid, cumulative (€M)")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#E5E5E5")
    ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")


if __name__ == "__main__":
    main()
