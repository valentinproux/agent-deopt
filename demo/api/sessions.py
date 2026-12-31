"""Simulations in memory, bounded in number and in idle time."""

from __future__ import annotations

import time
from collections import OrderedDict
from collections.abc import Callable
from uuid import uuid4

from demo.api.simulation import Simulation


class Sessions:
    """Least recently used first. Beyond `limit`, the one left alone the longest is dropped."""

    def __init__(
        self,
        limit: int = 50,
        idle_seconds: float = 1_800,
        clock: Callable[[], float] = time.monotonic,
    ):
        self.limit = limit
        self.idle_seconds = idle_seconds
        self._clock = clock
        self._entries: OrderedDict[str, tuple[Simulation, float]] = OrderedDict()

    def __len__(self) -> int:
        return len(self._entries)

    def add(self, simulation: Simulation) -> str:
        self._drop_idle()
        while len(self._entries) >= self.limit:
            self._entries.popitem(last=False)
        key = uuid4().hex
        self._entries[key] = (simulation, self._clock())
        return key

    def get(self, key: str) -> Simulation:
        """Raise KeyError when the simulation is unknown or has expired."""
        self._drop_idle()
        simulation, _ = self._entries.pop(key)
        self._entries[key] = (simulation, self._clock())
        return simulation

    def _drop_idle(self) -> None:
        oldest_allowed = self._clock() - self.idle_seconds
        while self._entries and next(iter(self._entries.values()))[1] < oldest_allowed:
            self._entries.popitem(last=False)
