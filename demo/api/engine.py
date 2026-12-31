"""The runtime of `deopt.runtime.run`, fed a few invoices at a time.

`run` needs the whole stream up front. A live demo does not have it, so this engine keeps the
same logic as explicit state. `tests/demo` checks that both give the same decisions and alarms.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np
import pandas as pd

from deopt.program import Program
from deopt.runtime import Config, Policy, new_detector, qualifies

Source = Literal["program", "audit", "reference"]
State = Literal["fast", "fallback", "rebuilding"]
ALARMS = ("fields", "document", "guard", "audit")


@dataclass(frozen=True)
class Verdict:
    action: int
    source: Source


@dataclass(frozen=True)
class Event:
    index: int
    kind: str  # an alarm, or "unknown_input", "rejected", "rebuilt"


class Engine:
    def __init__(self, program: Program, policy: Policy, config: Config):
        if policy.always_reference or policy.audit == "amount" or policy.detector == "segments":
            raise ValueError(f"policy not supported live: {policy.name}")
        self.policy = policy
        self.config = config
        self.position = 0
        self.events: list[Event] = []
        self._install(program)

    @property
    def state(self) -> State:
        if self._program is not None:
            return "fast"
        return "fallback" if len(self._traces) < self._training_size else "rebuilding"

    @property
    def progress(self) -> tuple[int, int] | None:
        """Decisions gathered and needed: first to learn from, then to test the new program."""
        done, cut = len(self._traces), self._training_size
        if self.state == "fast":
            return None
        return (done, cut) if done < cut else (done - cut, self._target - cut)

    def feed(
        self, frame: pd.DataFrame, document: np.ndarray, reference: np.ndarray, draw: np.ndarray
    ) -> list[Verdict]:
        """Decide a few invoices in order. The result does not depend on how they are grouped."""
        verdicts = []
        ready = None  # the program whose predictions are at hand
        for k in range(len(frame)):
            if self._program is not None and not self._program.accepts_fields(tuple(frame.columns)):
                self._fall_back("fields")
            if self._program is not None and self._program is not ready:
                ready = self._program
                predicted = ready.run(frame)
                broken = ready.guard(frame) if self.policy.guards else np.zeros(len(frame), bool)
            if self._program is not None and self._document_changed(document[k]):
                self._fall_back("document")
            if self._program is None:
                verdict = self._follow_reference(frame.iloc[k : k + 1], document[k], reference[k])
            elif broken[k]:
                verdict = self._leave_to_reference(reference[k])
            else:
                verdict = self._trust_program(predicted[k], reference[k], draw[k])
            verdicts.append(verdict)
            self.position += 1
        return verdicts

    def _install(self, program: Program) -> None:
        self._program: Program | None = program
        self._detector = (
            new_detector(self.policy, self.config, program, self.config.tolerated_disagreement)
            if self.policy.audit
            else None
        )
        self._guard_hits: list[int] = []
        self._restart_collection()

    def _restart_collection(self) -> None:
        self._traces: list[tuple[pd.DataFrame, int]] = []
        self._target = self.config.rebuild_traces
        self._attempt = 0

    @property
    def _training_size(self) -> int:
        return int(0.6 * self._target)

    def _document_changed(self, version: int) -> bool:
        return self.policy.probe and version != self._program.document

    def _record(self, kind: str) -> None:
        self.events.append(Event(self.position, kind))

    def _fall_back(self, alarm: str) -> None:
        self._record(alarm)
        self._program = None

    def _trust_program(self, predicted: int, reference: int, draw: float) -> Verdict:
        if self._detector is None or draw >= self.config.audit_rate:
            return Verdict(int(predicted), "program")
        if self._detector.update(float(predicted != reference)):
            self._fall_back("audit")
        return Verdict(int(reference), "audit")

    def _leave_to_reference(self, reference: int) -> Verdict:
        oldest = self.position - self.config.guard_window
        self._guard_hits = [h for h in self._guard_hits if h > oldest]
        if not self._guard_hits:
            self._record("unknown_input")
        self._guard_hits.append(self.position)
        if len(self._guard_hits) >= self.config.guard_hits:
            self._fall_back("guard")
        return Verdict(int(reference), "reference")

    def _follow_reference(self, row: pd.DataFrame, document: int, reference: int) -> Verdict:
        if self._traces and not self._traces[0][0].columns.equals(row.columns):
            self._restart_collection()
        self._traces.append((row, int(reference)))
        if len(self._traces) == self._target:
            self._try_rebuild(int(document))
        return Verdict(int(reference), "reference")

    def _try_rebuild(self, document: int) -> None:
        """Learn from the first traces, test on the others, go back only if the test passes."""
        frame = pd.concat([row for row, _ in self._traces])
        labels = np.array([label for _, label in self._traces])
        cut = self._training_size
        self._attempt += 1
        if len(np.unique(labels[:cut])) > 1:
            candidate = Program(frame.iloc[:cut], labels[:cut], document)
            errors = int((candidate.run(frame.iloc[cut:]) != labels[cut:]).sum())
            if qualifies(errors, len(labels) - cut, self._attempt, self.config.qualify_limit):
                self._record("rebuilt")
                self._install(Program(frame, labels, document))
                return
        self._record("rejected")
        self._target += self.config.rebuild_traces // 2
