"""The compiled artifact: a small program learned from the reference agent's decisions."""

from __future__ import annotations

from itertools import permutations

import numpy as np
import pandas as pd
from sklearn.tree import DecisionTreeClassifier


class Program:
    """Decision tree over raw fields and ratios, plus the assumptions its guards check.

    A tree stands in for the code a trace compiler would emit: cheap, deterministic, and
    blind to anything its training traces did not show.
    """

    def __init__(self, frame: pd.DataFrame, decisions: np.ndarray, document: int):
        self.fields = tuple(frame.columns)
        self.document = document
        self._text = [c for c in frame if not pd.api.types.is_numeric_dtype(frame[c])]
        self._numeric = [c for c in frame if c not in self._text]
        self.known = {c: tuple(sorted(frame[c].unique())) for c in self._text}
        self.high = {c: 1.5 * frame[c].max() for c in self._numeric}
        self._tree = DecisionTreeClassifier(min_samples_leaf=5, random_state=0)
        self._tree.fit(self._features(frame), decisions)

    def _features(self, frame: pd.DataFrame) -> np.ndarray:
        columns = [frame[c].to_numpy(float) for c in self._numeric]
        columns += [
            frame[a].to_numpy(float) / (frame[b].to_numpy(float) + 1e-9)
            for a, b in permutations(self._numeric, 2)
        ]
        columns += [
            (frame[c] == value).to_numpy(float) for c in self._text for value in self.known[c]
        ]
        return np.column_stack(columns)

    def accepts_fields(self, fields: tuple[str, ...]) -> bool:
        return fields == self.fields

    def run(self, frame: pd.DataFrame) -> np.ndarray:
        return self._tree.predict(self._features(frame))

    def guard(self, frame: pd.DataFrame) -> np.ndarray:
        """True where an input breaks an assumption: unseen category or out-of-range number."""
        broken = np.zeros(len(frame), dtype=bool)
        for column, values in self.known.items():
            broken |= ~frame[column].isin(values).to_numpy()
        for column, limit in self.high.items():
            broken |= frame[column].to_numpy() > limit
        return broken
