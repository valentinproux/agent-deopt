"""Synthetic supplier-invoice stream with a business rule that can change.

Each scenario changes one thing at a known time. Truth is the rule in force, so every
silent error is observable here, which it never is in production.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
import pandas as pd

PAY, HOLD, MANAGER = 0, 1, 2
ACTIONS = ("pay", "hold", "manager")
CATEGORIES = ("services", "supplies", "it", "transport")
SCENARIOS = (
    "stable",
    "reworded",
    "inflation",
    "renamed",
    "new_category",
    "announced",
    "oral",
    "exemption",
    "cents",
)
# Amendment 2. Kept apart so that study 1 still runs exactly its own nine scenarios.
LATE_BY = 500
RAMP = 4_000
SECOND_CHANGE = {"double": 4_000, "double_close": 800}  # invoices after the first change
LATER_SCENARIOS = ("announced_late", "gradual", *SECOND_CHANGE)
BENIGN = ("stable", "reworded", "inflation")


@dataclass(frozen=True)
class Rule:
    """The approval rule in force. Amounts are in euros."""

    manager_above: float = 10_000.0
    tolerance: float = 0.02
    always_manager: tuple[str, ...] = ()
    blocked: tuple[str, ...] = ()

    def decide(self, euros: np.ndarray, received: np.ndarray, category: np.ndarray) -> np.ndarray:
        out = np.full(len(euros), PAY)
        out[(euros > self.manager_above) | np.isin(category, self.always_manager)] = MANAGER
        out[(euros > (1 + self.tolerance) * received) | np.isin(category, self.blocked)] = HOLD
        return out


@dataclass
class Stream:
    """What the agent sees (`frame`, `document`) and what only the simulator knows."""

    frame: pd.DataFrame
    document: np.ndarray  # version of the written rule, readable for free by a probe
    renamed_from: int | None  # index at which `amount` becomes `total_amount`
    euros: np.ndarray
    truth: np.ndarray


def _invoices(rng: np.random.Generator, n: int) -> pd.DataFrame:
    amount = np.clip(rng.lognormal(np.log(2_500), 1.1, n), 20, 200_000).round(2)
    kind = rng.choice(3, n, p=[0.88, 0.08, 0.04])  # match, over-billed, no purchase order
    received = amount * (1 + rng.uniform(-0.005, 0.005, n))
    received = np.where(kind == 1, amount / (1 + rng.uniform(0.04, 0.4, n)), received)
    received = np.where(kind == 2, 0.0, received).round(2)
    return pd.DataFrame(
        {
            "amount": amount,
            "received_value": received,
            "category": rng.choice(CATEGORIES, n, p=[0.4, 0.3, 0.2, 0.1]),
            "vat_rate": rng.choice([0.055, 0.1, 0.2], n, p=[0.1, 0.15, 0.75]),
            "supplier_age_days": rng.integers(1, 4_000, n),
        }
    )


def make_stream(
    scenario: str,
    seed: int,
    n: int = 12_000,
    change: int = 4_000,
    threshold: float = 5_000.0,
    late_by: int = LATE_BY,
) -> Stream:
    """`threshold` is the new approval limit, `late_by` how far the rule trails its document."""
    if scenario not in SCENARIOS + LATER_SCENARIOS:
        raise ValueError(f"unknown scenario: {scenario}")
    rng = np.random.default_rng([seed, 1])
    frame = _invoices(rng, n)
    after = np.arange(n) >= change
    before_rule = Rule()
    after_rule = before_rule
    applies = after
    document = np.zeros(n, dtype=int)
    renamed_from = None

    if scenario == "inflation":
        frame.loc[after, ["amount", "received_value"]] *= 1.2
    elif scenario == "new_category":
        moved = after & (rng.random(n) < 0.08)
        frame.loc[moved, "category"] = "marketplace"
        after_rule = replace(before_rule, blocked=("marketplace",))
    elif scenario in ("announced", "oral", *LATER_SCENARIOS):
        after_rule = replace(before_rule, manager_above=threshold)
    elif scenario == "exemption":
        after_rule = replace(before_rule, always_manager=("transport",))
    elif scenario == "renamed":
        renamed_from = change
    if scenario == "announced_late":
        applies = np.arange(n) >= change + late_by
    elif scenario == "gradual":
        applies = rng.random(n) < (np.arange(n) - change) / RAMP
    if scenario in ("announced", "announced_late", "reworded"):
        document[after] = 1

    euros = frame["amount"].to_numpy().copy()
    received = frame["received_value"].to_numpy().copy()
    category = frame["category"].to_numpy()
    truth = np.where(
        applies,
        after_rule.decide(euros, received, category),
        before_rule.decide(euros, received, category),
    )
    if scenario in SECOND_CHANGE:
        last_rule = replace(after_rule, always_manager=("transport",))
        last = np.arange(n) >= change + SECOND_CHANGE[scenario]
        truth = np.where(last, last_rule.decide(euros, received, category), truth)
    if scenario == "cents":
        frame.loc[after, ["amount", "received_value"]] *= 100
    return Stream(frame, document, renamed_from, euros, truth)


def reference_decisions(truth: np.ndarray, seed: int, error: float = 0.01) -> np.ndarray:
    """The expensive reference: right except for a fraction `error` of random slips."""
    rng = np.random.default_rng([seed, 2])
    slip = rng.random(len(truth)) < error
    return np.where(slip, (truth + rng.integers(1, 3, len(truth))) % 3, truth)
