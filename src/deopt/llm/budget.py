"""A spending cap that survives restarts and is shared by every process using the same file.

Each call first reserves the most it could cost, then settles at its real cost. A call that is
interrupted never settles and stays counted at its maximum: we may stop too early, never too late.
"""

from __future__ import annotations

import math
import sqlite3
from contextlib import closing
from pathlib import Path

from deopt.llm.chat import LLMError

PROJECT_CAP_EUR = 25.0


class BudgetExceededError(LLMError):
    """The next call could go over the cap. It was not sent."""


def _micro(euros: float) -> int:
    """Whole millionths of a euro, rounded up, so that sums are exact."""
    return math.ceil(euros * 1_000_000)


class Budget:
    def __init__(self, path: Path, cap_eur: float = PROJECT_CAP_EUR) -> None:
        if not 0 <= cap_eur <= PROJECT_CAP_EUR:
            raise ValueError(f"the cap must be between 0 and {PROJECT_CAP_EUR:g} euros")
        self.path = path
        self.cap_eur = cap_eur
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS spending ("
                "id INTEGER PRIMARY KEY, at TEXT DEFAULT CURRENT_TIMESTAMP, model TEXT NOT NULL, "
                "micro_eur INTEGER NOT NULL, settled INTEGER NOT NULL DEFAULT 0)"
            )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, timeout=30, isolation_level=None)

    def spent_eur(self) -> float:
        with closing(self._connect()) as db:
            return self._spent(db) / 1_000_000

    @staticmethod
    def _spent(db: sqlite3.Connection) -> int:
        return db.execute("SELECT COALESCE(SUM(micro_eur), 0) FROM spending").fetchone()[0]

    def reserve(self, model: str, max_eur: float) -> int:
        """Count `max_eur` as spent and return a reservation id, or refuse."""
        amount = _micro(max_eur)
        with closing(self._connect()) as db:
            # IMMEDIATE takes the write lock before reading the total: two processes cannot both
            # see the same remaining budget and spend it.
            db.execute("BEGIN IMMEDIATE")
            spent = self._spent(db)
            if amount and spent + amount > _micro(self.cap_eur):
                db.execute("ROLLBACK")
                raise BudgetExceededError(
                    f"{spent / 1e6:.4f} euros spent, next call may cost {max_eur:.4f}, "
                    f"cap is {self.cap_eur:g}"
                )
            row = db.execute(
                "INSERT INTO spending (model, micro_eur) VALUES (?, ?)", (model, amount)
            )
            db.execute("COMMIT")
            return row.lastrowid

    def settle(self, reservation: int, euros: float) -> None:
        """Replace the reserved maximum by the real cost."""
        with closing(self._connect()) as db:
            db.execute(
                "UPDATE spending SET micro_eur = ?, settled = 1 WHERE id = ?",
                (_micro(euros), reservation),
            )
