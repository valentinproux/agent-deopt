"""Figures: exposure over time after an unwritten change, false alarms, audits against schedules.

Exposure is money paid against the rule in force. It was owed, only the approval was missing.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from deopt.experiment import CHANGE, prepare
from deopt.runtime import POLICIES, Config, run
from deopt.world import PAY

OUT = Path("results")
CONFIG = Config(tolerated_disagreement=0.02, run_length=1_000)
STYLE = {"probes": ("#B4532A", "Guards and probes only"), "audit": ("#1F5FA8", "With 5% audits")}


def cumulative_exposure(scenario: str, seeds: range) -> dict[str, np.ndarray]:
    exposure: dict[str, list[np.ndarray]] = {name: [] for name in STYLE}
    for seed in seeds:
        s = prepare(scenario, seed)
        for policy in POLICIES:
            if policy.name in STYLE:
                out = run(s.stream, s.reference, s.program, policy, s.history.euros, seed, CONFIG)
                wrong = (out.decisions == PAY) & (s.stream.truth != PAY)
                exposure[policy.name].append(np.cumsum(s.stream.euros * wrong))
    return {name: np.mean(runs, axis=0) for name, runs in exposure.items()}


def recede(ax, grid: str) -> None:
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis=grid, color="#E5E5E5")
    ax.set_axisbelow(True)


def silent_change(path: Path) -> None:
    exposure = cumulative_exposure("oral", range(1_000, 1_040))
    fig, ax = plt.subplots(figsize=(8, 4.2), dpi=160)
    for name, series in exposure.items():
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
    ax.set_ylabel("Paid against the rule, cumulative (€M)")
    recede(ax, "y")
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")


def false_alarms(path: Path) -> None:
    """Reads study 1d: how often a stable stream rings when the reference makes mistakes."""
    table = pd.read_csv(OUT / "study1d_summary.csv")
    stable = table[(table["scenario"] == "stable") & (table["audit_rate"] == 0.05)]
    labels = {"fixed": "Tolerance fixed at 2%", "qualified": "Tolerance from held-out traces"}
    colours = {"fixed": "#B4532A", "qualified": "#1F5FA8"}
    fig, ax = plt.subplots(figsize=(8, 4), dpi=160)
    for name, label in labels.items():
        rows = stable[stable["policy"] == name]
        x, y = 100 * rows["reference_error"], 100 * rows["false_alarm"]
        ax.plot(x, y, color=colours[name], linewidth=2, marker="o", markersize=8)
        ax.annotate(
            f"{label}\n{y.iloc[-1]:.0f}% of streams",
            (x.iloc[-1], y.iloc[-1]),
            xytext=(12, 0),
            textcoords="offset points",
            va="center",
        )
    ax.set_xticks([0, 1, 3, 5])
    ax.set_ylim(0, 105)
    ax.set_xlabel("Errors of the reference (%)")
    ax.set_ylabel("Stable streams with a false alarm (%)")
    recede(ax, "y")
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")


def audits_against_schedules(path: Path) -> None:
    """Reads study 1g: exposure removed at the same number of reference calls."""
    names = {
        "audit": "Audits, e-detector",
        "five_alike": "Audits, five alike",
        "every_1000": "Rebuild every 1,000",
        "every_2000": "Rebuild every 2,000",
        "every_3000": "Rebuild every 3,000",
        "every_6000": "Rebuild every 6,000",
    }
    table = pd.read_csv(OUT / "study1g_summary.csv")
    table = table[table["change"] == "all"].set_index(["scenario", "policy"])
    titles = {
        "oral": "Threshold lowered (14% of invoices)",
        "exemption": "Transport to a manager (8%)",
    }
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.8), dpi=160, sharey=True, sharex=True)
    for ax, (scenario, title) in zip(axes, titles.items(), strict=True):
        for row, name in enumerate(names):
            cell = (
                100 * table.loc[(scenario, name), ["reduction", "reduction_low", "reduction_high"]]
            )
            colour = "#B4532A" if name.startswith("every") else "#1F5FA8"
            ax.plot(cell.iloc[1:], [row, row], color=colour, linewidth=2)
            ax.plot(cell.iloc[0], row, "o", color=colour, markersize=8)
            ax.annotate(
                f"{cell.iloc[0]:.0f}%",
                (cell.iloc[0], row),
                xytext=(0, 8),
                textcoords="offset points",
                ha="center",
                fontsize=9,
            )
        ax.set_title(title, fontsize=10, loc="left")
        ax.set_xlabel("Exposure removed (%), 95% interval")
        recede(ax, "x")
    axes[0].set_yticks(range(len(names)), names.values())
    axes[0].set_ylim(len(names) - 0.5, -0.7)
    axes[0].set_xlim(0, 100)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")


def main() -> None:
    silent_change(OUT / "silent_change.png")
    false_alarms(OUT / "false_alarms.png")
    audits_against_schedules(OUT / "schedules.png")


if __name__ == "__main__":
    main()
