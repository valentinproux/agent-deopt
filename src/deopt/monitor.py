"""Change detectors fed by audits.

`EDetector` is a Shiryaev-Roberts e-detector (Shin, Ramdas, Rinaldo, arXiv 2203.03532).
For non-negative observations Z_t whose conditional mean is at most `bound`, each factor
1 + bet * (Z_t - bound) has conditional mean at most 1. Summing the products started at
every past time gives a statistic M with E[M_t] <= t, so stopping at M >= `run_length`
makes the expected time to a false alarm at least `run_length` observations.
"""

from __future__ import annotations

from collections import Counter, deque

import numpy as np


class EDetector:
    def __init__(
        self,
        bound: float,
        run_length: float,
        multiples: tuple[float, ...] = (1.5, 2, 3, 5, 10),
    ):
        if not 0 < bound < 1:
            raise ValueError("bound must be in (0, 1)")
        if run_length <= 1:
            raise ValueError("run_length must exceed 1")
        targets = np.array([m * bound for m in multiples if m * bound < 1])
        if targets.size == 0:
            raise ValueError("no alternative above the bound")
        self.bound = bound
        self.run_length = run_length
        self._bets = (targets - bound) / (bound * (1 - bound))
        self._state = np.zeros(targets.size)

    @property
    def value(self) -> float:
        return float(self._state.mean())

    def update(self, observation: float) -> bool:
        """Feed one observation; True means the alarm is raised."""
        if observation < 0:
            raise ValueError("observations must be non-negative")
        self._state = (self._state + 1) * (1 + self._bets * (observation - self.bound))
        return self.value >= self.run_length


class WindowDetector:
    """The usual baseline: alarm when the last audits disagree too often."""

    def __init__(self, size: int = 50, limit: float = 0.10):
        self.limit = limit
        self._last: deque[float] = deque(maxlen=size)

    @property
    def value(self) -> float:
        """Share of disagreements, zero until the window is full."""
        full = len(self._last) == self._last.maxlen
        return sum(self._last) / len(self._last) if full else 0.0

    def update(self, observation: float) -> bool:
        self._last.append(observation)
        return self.value > self.limit


class SegmentedEDetector:
    """Sum of one e-detector per segment, which is itself an e-detector.

    A segment only moves with its own audits, so E[M_s] <= N_s, its own number of audits.
    These add up to t: the sum already satisfies E[M_t] <= t, and averaging would multiply
    the threshold by the number of segments for nothing. A segment may therefore join at its
    first audit. `worst` names the one that carries most of the evidence.
    """

    def __init__(self, segments: tuple[str, ...], bound: float, run_length: float):
        if not segments:
            raise ValueError("at least one segment is needed")
        self.run_length = run_length
        self._bound = bound
        self._detectors = {s: EDetector(bound, run_length) for s in segments}

    @property
    def value(self) -> float:
        return sum(d.value for d in self._detectors.values())

    @property
    def worst(self) -> str:
        return max(self._detectors, key=lambda s: self._detectors[s].value)

    def update(self, segment: str, observation: float) -> bool:
        if segment not in self._detectors:
            self._detectors[segment] = EDetector(self._bound, self.run_length)
        self._detectors[segment].update(observation)
        return self.value >= self.run_length


class CountAndEurosDetector:
    """Average of an e-detector counting disagreements and one weighing them in euros.

    Both take one step per invoice, audited or not. Sharing that clock is what makes the
    average an e-detector: E[M_t] <= t for each, with the same t.
    """

    def __init__(self, bound: float, run_length: float):
        self.run_length = run_length
        self._count = EDetector(bound, run_length)
        self._euros = EDetector(bound, run_length)

    @property
    def value(self) -> float:
        return (self._count.value + self._euros.value) / 2

    def update(self, counted: float, weighed: float) -> bool:
        self._count.update(counted)
        self._euros.update(weighed)
        return self.value >= self.run_length


class AlikeRule:
    """The rule of thumb: alarm at the fifth disagreement of the same kind, ever."""

    def __init__(self, limit: int = 5):
        self.limit = limit
        self._seen: Counter[tuple[int, int]] = Counter()

    def update(self, program: int, reference: int) -> bool:
        self._seen[program, reference] += 1
        return self._seen[program, reference] >= self.limit


class BernoulliCusum:
    """Page's CUSUM for a rise from `before` to `after`."""

    def __init__(self, before: float, after: float, threshold: float):
        self.threshold = threshold
        self._hit = float(np.log(after / before))
        self._miss = float(np.log((1 - after) / (1 - before)))
        self._state = 0.0

    @property
    def value(self) -> float:
        return self._state

    def update(self, observation: float) -> bool:
        self._state = max(0.0, self._state + (self._hit if observation else self._miss))
        return self._state >= self.threshold
