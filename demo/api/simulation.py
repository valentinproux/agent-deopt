"""One visitor's run: a single invoice stream, two engines, and rules that change on demand."""

from __future__ import annotations

from dataclasses import dataclass, replace
from functools import cache

import numpy as np

from demo.api.engine import Engine, Verdict
from deopt.amendment1 import NULL, RUN_LENGTH
from deopt.program import Program
from deopt.runtime import POLICIES, Config
from deopt.world import ACTIONS, PAY, Rule, make_stream, reference_decisions

HORIZON = 12_000
CONFIG = Config(tolerated_disagreement=NULL, run_length=RUN_LENGTH)
SIDES = {"unmonitored": "compiled", "monitored": "audit"}  # side on screen -> policy of the study
SHOWN_ROWS = 12
CURVE_POINTS = 160


@dataclass(frozen=True)
class Change:
    """The scenarios of the study that make the program wrong, expressed so that they can add up."""

    rule: dict
    updates_document: bool = False
    adds_category: bool = False


CHANGES = {
    "oral": Change({"manager_above": 5_000.0}),
    "announced": Change({"manager_above": 5_000.0}, updates_document=True),
    "exemption": Change({"always_manager": ("transport",)}),
    "new_category": Change({"blocked": ("marketplace",)}, adds_category=True),
}


@cache
def compiled_program() -> Program:
    """The program every run starts from, learned from 2,000 past decisions of the reference."""
    history = make_stream("stable", 100_000, n=2_000)
    return Program(history.frame, reference_decisions(history.truth, 100_000), document=0)


class Simulation:
    def __init__(self, seed: int = 0, horizon: int = HORIZON):
        self.seed = seed
        self.position = 0
        self.changes: dict[str, int] = {}
        self.stream = make_stream("stable", seed, n=horizon)
        self.reference = reference_decisions(self.stream.truth, seed)
        self._rule = Rule()
        self._draw = np.random.default_rng([seed, 3]).random(horizon)
        policies = {p.name: p for p in POLICIES}
        self.engines = {
            side: Engine(compiled_program(), policies[name], CONFIG) for side, name in SIDES.items()
        }
        self.verdicts: dict[str, list[Verdict]] = {side: [] for side in SIDES}
        self._losses = {side: np.zeros(horizon) for side in SIDES}

    @property
    def horizon(self) -> int:
        return len(self.stream.truth)

    def advance(self, count: int) -> None:
        now = slice(self.position, min(self.position + count, self.horizon))
        euros, truth = self.stream.euros[now], self.stream.truth[now]
        for side, engine in self.engines.items():
            verdicts = engine.feed(
                self.stream.frame.iloc[now],
                self.stream.document[now],
                self.reference[now],
                self._draw[now],
            )
            paid = np.array([v.action == PAY for v in verdicts], dtype=bool)
            self._losses[side][now] = np.where(paid & (truth != PAY), euros, 0.0)
            self.verdicts[side] += verdicts
        self.position = now.stop

    def change_rule(self, name: str) -> None:
        """Change the rule from the next invoice on. Past invoices keep the rule of their time."""
        if name in self.changes:
            raise ValueError(f"already in force: {name}")
        change, later = CHANGES[name], np.arange(self.horizon) >= self.position
        stream = self.stream
        self._rule = replace(self._rule, **change.rule)
        if change.adds_category:
            moved = make_stream("new_category", self.seed, self.horizon, self.position)
            stream.frame["category"] = moved.frame["category"]
        if change.updates_document:
            stream.document[later] += 1
        decided = self._rule.decide(
            stream.euros,
            stream.frame["received_value"].to_numpy(),
            stream.frame["category"].to_numpy(),
        )
        stream.truth = np.where(later, decided, stream.truth)
        self.reference = reference_decisions(stream.truth, self.seed)
        self.changes[name] = self.position

    def snapshot(self) -> dict:
        """Everything the page shows. It holds no state of its own, so a reload loses nothing."""
        return {
            "position": self.position,
            "horizon": self.horizon,
            "changes": [{"name": n, "index": i} for n, i in self.changes.items()],
            "sides": {side: self._side(side) for side in SIDES},
            "rows": [
                self._row(i) for i in range(max(0, self.position - SHOWN_ROWS), self.position)
            ],
            "curve": self._curve(),
            "events": [
                {"index": e.index, "kind": e.kind} for e in self.engines["monitored"].events
            ],
        }

    def _side(self, side: str) -> dict:
        engine = self.engines[side]
        called = sum(v.source != "program" for v in self.verdicts[side])
        return {
            "state": engine.state,
            "progress": engine.progress,
            "wrongly_paid": float(self._losses[side].sum()),
            "reference_share": called / max(self.position, 1),
        }

    def _row(self, i: int) -> dict:
        row = {
            "index": i,
            "amount": float(self.stream.euros[i]),
            "category": str(self.stream.frame["category"].iat[i]),
        }
        for side in SIDES:
            verdict = self.verdicts[side][i]
            row[side] = {
                "action": ACTIONS[verdict.action],
                "source": verdict.source,
                "wrongly_paid": bool(self._losses[side][i] > 0),
            }
        return row

    def _curve(self) -> list[dict]:
        """Cumulative euros wrongly paid, thinned to what a screen can show."""
        counts = np.unique(np.linspace(0, self.position, CURVE_POINTS).round().astype(int))
        totals = {s: np.concatenate([[0.0], self._losses[s].cumsum()])[counts] for s in SIDES}
        return [
            {"count": int(c), **{s: float(totals[s][k]) for s in SIDES}}
            for k, c in enumerate(counts)
        ]
