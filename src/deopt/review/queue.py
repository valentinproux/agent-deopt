"""The queue where a person re-checks a small share of the program's decisions.

Everything is an append-only ledger in SQLite, and every figure is recomputed from it. Three rules
protect the change detector:

- the draw is written down before the program's decision is, so it cannot depend on it;
- the program's decision is only given to someone who has already answered;
- the detector reads the first answers in the order of the draw, never in the order of arrival.
"""

from __future__ import annotations

import json
import sqlite3
import time
from collections import Counter, defaultdict
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from typing import Literal, get_args

from deopt.contracts import Action, Json
from deopt.monitor import EDetector
from deopt.review.draw import draw
from deopt.review.groups import Reading

State = Literal["to_review", "reviewed", "expired", "skipped"]
DAY = 86_400.0

_SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (tolerated REAL, run_length REAL);
CREATE TABLE IF NOT EXISTS draws (
    position INTEGER PRIMARY KEY, case_id TEXT UNIQUE NOT NULL, value REAL, rate REAL,
    selected INTEGER, second INTEGER, drawn_at REAL, deadline REAL
);
CREATE TABLE IF NOT EXISTS decisions (
    case_id TEXT PRIMARY KEY, action TEXT, facts TEXT, decided_at REAL
);
CREATE TABLE IF NOT EXISTS openings (case_id TEXT, reviewer TEXT, opened_at REAL);
CREATE TABLE IF NOT EXISTS skips (
    case_id TEXT PRIMARY KEY, reviewer TEXT, skip_reason TEXT, skipped_at REAL
);
CREATE TABLE IF NOT EXISTS answers (
    id INTEGER PRIMARY KEY, case_id TEXT, reviewer TEXT, action TEXT, reason TEXT, answered_at REAL
);
CREATE TABLE IF NOT EXISTS restarts (after_position INTEGER, note TEXT, restarted_at REAL);
CREATE INDEX IF NOT EXISTS answers_by_case ON answers (case_id);
"""


@dataclass(frozen=True)
class ReviewConfig:
    secret: str
    rate: float = 0.02
    second_rate: float = 0.10  # share of the drawn cases that two people read
    tolerated_disagreement: float = 0.04  # slips of the person plus normal errors of the program
    run_length: float = 1_000  # reviews before a false alarm, in expectation, at least
    days_to_answer: float = 5
    hold_minutes: float = 30  # an opened case is not offered to somebody else for that long
    missing_limit: float = 0.10  # share of cases closed without an answer that calls for a warning


@dataclass(frozen=True)
class Answer:
    reviewer: str
    action: Action
    reason: str
    answered_at: float


@dataclass(frozen=True)
class OpenCase:
    """What a reviewer gets before answering. It must never hold the program's decision."""

    case_id: str
    deadline: float


@dataclass(frozen=True)
class Reveal:
    case_id: str
    program: Action
    person: Action
    agrees: bool
    counted: bool  # False for a late answer or a second reading: kept, but not in the test


@dataclass(frozen=True)
class Alarm:
    case_id: str
    reviews: int


@dataclass(frozen=True)
class Status:
    """Where the queue stands since the last restart, except for `drawn` and `states`."""

    drawn: int  # cases that went through the draw
    states: Mapping[State, int]
    reviews: int  # answers the detector can read
    disagreements: int
    evidence: float  # the alarm rings when it reaches `threshold`
    threshold: float
    alarm: Alarm | None
    waiting: int  # answers the detector cannot read yet, because an older case is still open
    late: int
    missing: int  # cases closed without an answer in time
    missing_rate: float
    missing_by_action: Mapping[Action, tuple[int, int]]  # program's action: (missing, closed)
    alarm_if_missing_disagreed: bool
    corrections: int
    corrections_towards_program: int
    second_readings: int
    second_readings_differing: int
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class _Case:
    position: int
    case_id: str
    deadline: float
    second: bool
    program: Action | None
    facts: Mapping[str, Json]
    skipped: bool
    answers: tuple[Answer, ...]

    @cached_property
    def by_reviewer(self) -> dict[str, list[Answer]]:
        """Answers of each person, in the order in which people first answered."""
        found = defaultdict(list)
        for answer in self.answers:
            found[answer.reviewer].append(answer)
        return dict(found)

    @property
    def in_time(self) -> bool:
        # A skip is refused once an answer exists, so an answer next to a skip came after it.
        answered = bool(self.answers) and self.answers[0].answered_at <= self.deadline
        return answered and not self.skipped

    def state(self, now: float) -> State:
        if self.answers:
            return "reviewed"
        if self.skipped:
            return "skipped"
        return "expired" if now > self.deadline else "to_review"

    def is_open(self, now: float) -> bool:
        """Whether an answer could still enter the test."""
        return not self.answers and not self.skipped and now <= self.deadline


class ReviewQueue:
    def __init__(
        self,
        config: ReviewConfig,
        path: str | Path = ":memory:",
        clock: Callable[[], float] = time.time,
    ):
        self.config = config
        self._clock = clock
        # Requests are handled one at a time, but not always by the same thread.
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.executescript(_SCHEMA)
        wanted = (config.tolerated_disagreement, config.run_length)
        stored = self._one("SELECT * FROM settings")
        if stored is None:
            self._write("INSERT INTO settings VALUES (?, ?)", *wanted)
        elif tuple(stored) != wanted:
            # The detector is replayed from the ledger: new settings would rewrite past alarms.
            raise ValueError("this queue was created with other detector settings")

    def close(self) -> None:
        self._db.close()

    # The program's side

    def register(self, case_id: str) -> bool:
        """Draw a case and write the result down. To be called before the program decides."""
        config, now = self.config, self._clock()
        value = draw(config.secret, case_id)
        selected = value < config.rate
        second = selected and draw(config.secret, case_id, "second") < config.second_rate
        try:
            self._write(
                "INSERT INTO draws (case_id, value, rate, selected, second, drawn_at, deadline)"
                " VALUES (?, ?, ?, ?, ?, ?, ?)",
                *(case_id, value, config.rate, selected, second),
                *(now, now + config.days_to_answer * DAY),
            )
        except sqlite3.IntegrityError:
            raise ValueError(f"already drawn: {case_id}") from None
        return selected

    def record(self, case_id: str, action: Action, facts: Mapping[str, Json]) -> None:
        """Store the program's decision. `facts` are the values used to group disagreements."""
        _check_action(action)
        if self._one("SELECT 1 FROM draws WHERE case_id = ?", case_id) is None:
            raise ValueError(f"no draw before the decision: {case_id}")
        try:
            self._write(
                "INSERT INTO decisions VALUES (?, ?, ?, ?)",
                *(case_id, action, json.dumps(facts), self._clock()),
            )
        except sqlite3.IntegrityError:
            raise ValueError(f"already decided: {case_id}") from None

    def restart(self, note: str) -> None:
        """Start the test afresh, once the program has been corrected. Older cases are left out."""
        last = self._one("SELECT COALESCE(MAX(position), 0) FROM draws")[0]
        self._write("INSERT INTO restarts VALUES (?, ?, ?)", last, note, self._clock())

    # The reviewer's side

    def next_case(self, reviewer: str) -> OpenCase | None:
        """The oldest case this person can answer; first readings come before second ones."""
        now = self._clock()
        held = {
            row["case_id"]
            for row in self._db.execute(
                "SELECT case_id FROM openings WHERE reviewer != ? AND opened_at > ?",
                (reviewer, now - 60 * self.config.hold_minutes),
            )
        }
        cases = [c for c in self._cases() if c.program]
        first = [c for c in cases if c.is_open(now) and c.case_id not in held]
        second = [
            c
            for c in cases
            if c.second and len(c.by_reviewer) == 1 and reviewer not in c.by_reviewer
        ]
        case = next(iter(first + second), None)
        if case is None:
            return None
        self._write("INSERT INTO openings VALUES (?, ?, ?)", case.case_id, reviewer, now)
        return OpenCase(case.case_id, case.deadline)

    def answer(self, case_id: str, reviewer: str, action: Action, reason: str) -> Reveal:
        """Record a blind answer, then tell what the program decided."""
        case = self._find(case_id)
        if case.program is None:
            raise ValueError(f"the program has not decided yet: {case_id}")
        if reviewer in case.by_reviewer:
            raise ValueError("already answered: use a correction")
        self._store_answer(case_id, reviewer, action, reason)
        return self.reveal(case_id, reviewer)

    def correct(self, case_id: str, reviewer: str, action: Action, reason: str) -> Reveal:
        """Replace one's answer. The first one is kept, and stays the one the detector reads."""
        if reviewer not in self._find(case_id).by_reviewer:
            raise ValueError("nothing to correct: no answer yet")
        self._store_answer(case_id, reviewer, action, reason)
        return self.reveal(case_id, reviewer)

    def skip(self, case_id: str, reviewer: str, reason: str) -> None:
        """Close a case without an answer. It counts as missing, whoever answers later."""
        case = self._find(case_id)
        if case.answers or case.skipped:
            raise ValueError(f"already closed: {case_id}")
        self._write(
            "INSERT INTO skips VALUES (?, ?, ?, ?)",
            *(case_id, reviewer, _check_reason(reason), self._clock()),
        )

    def reveal(self, case_id: str, reviewer: str) -> Reveal:
        case = self._find(case_id)
        if reviewer not in case.by_reviewer:
            raise PermissionError("answer first: the program's decision stays hidden until then")
        person = case.by_reviewer[reviewer][-1].action
        counted = case.in_time and case.answers[0].reviewer == reviewer
        return Reveal(case_id, case.program, person, person == case.program, counted)

    # What comes out

    def readings(self) -> list[Reading]:
        """Program against person since the last restart, late answers and corrections included."""
        start = self._start()
        return [
            Reading(c.case_id, c.program, c.by_reviewer[c.answers[0].reviewer][-1].action, c.facts)
            for c in self._cases()
            if c.position > start and c.answers
        ]

    def conflicts(self) -> list[str]:
        """Cases on which two readers still disagree: somebody has to settle them."""
        return [
            c.case_id
            for c in self._cases()
            if len({answers[-1].action for answers in c.by_reviewer.values()}) > 1
        ]

    def status(self) -> Status:
        now, start = self._clock(), self._start()
        everything = self._cases()
        cases = [c for c in everything if c.position > start]
        settled = _before_first_open(cases, now)
        observed = [c for c in settled if c.in_time]
        closed = [c for c in cases if not c.is_open(now)]
        missing = [c for c in closed if not c.in_time]
        missing_rate = len(missing) / len(closed) if closed else 0.0
        evidence, alarm = self._replay(observed)
        _, worst = self._replay(settled)
        changed = [
            (c.program, answers[-1].action)
            for c in cases
            for answers in c.by_reviewer.values()
            if answers[0].action != answers[-1].action
        ]
        towards_program = sum(program == last for program, last in changed)
        # First answers again: a correction may only be one reader giving in to the program.
        twice = [
            {answers[0].action for answers in c.by_reviewer.values()}
            for c in cases
            if len(c.by_reviewer) > 1
        ]
        return Status(
            drawn=self._one("SELECT COUNT(*) FROM draws")[0],
            states=Counter(c.state(now) for c in everything),
            reviews=len(observed),
            disagreements=sum(c.answers[0].action != c.program for c in observed),
            evidence=evidence,
            threshold=self.config.run_length,
            alarm=alarm,
            waiting=sum(c.in_time for c in cases[len(settled) :]),
            late=sum(bool(c.answers) for c in missing),
            missing=len(missing),
            missing_rate=missing_rate,
            missing_by_action={
                action: (
                    sum(c.program == action for c in missing),
                    sum(c.program == action for c in closed),
                )
                for action in get_args(Action)
            },
            alarm_if_missing_disagreed=worst is not None,
            corrections=len(changed),
            corrections_towards_program=towards_program,
            second_readings=len(twice),
            second_readings_differing=sum(len(actions) > 1 for actions in twice),
            warnings=self._warnings(missing_rate, worst and not alarm, towards_program),
        )

    def _warnings(
        self, missing_rate: float, hidden_alarm: bool, towards_program: int
    ) -> tuple[str, ...]:
        warnings = []
        if missing_rate > self.config.missing_limit:
            warnings.append(
                f"{missing_rate:.0%} of the closed cases have no answer in time. If the hard ones"
                " are the ones left out, a rule change can stay hidden."
            )
        if hidden_alarm:
            warnings.append(
                "No alarm so far, but it would ring if every unanswered case was a disagreement."
            )
        if towards_program:
            warnings.append(
                f"Answers changed to match the program after it was shown: {towards_program}."
                " The alarm still reads the first answers."
            )
        return tuple(warnings)

    def _replay(self, cases: list[_Case]) -> tuple[float, Alarm | None]:
        """Feed the detector from scratch, a missing answer counting as a disagreement.

        The alarm stays on: reading stops where it rang.
        """
        detector = EDetector(self.config.tolerated_disagreement, self.config.run_length)
        for count, case in enumerate(cases, start=1):
            disagrees = not case.in_time or case.answers[0].action != case.program
            if detector.update(float(disagrees)):
                return detector.value, Alarm(case.case_id, count)
        return detector.value, None

    # Storage

    def _start(self) -> int:
        return self._one("SELECT COALESCE(MAX(after_position), 0) FROM restarts")[0]

    def _find(self, case_id: str) -> _Case:
        cases = self._cases(case_id)
        if not cases:
            raise KeyError(f"not a case to review: {case_id}")
        return cases[0]

    def _cases(self, case_id: str | None = None) -> list[_Case]:
        """The selected cases in the order of the draw, with all that happened to them."""
        only, key = ("", ()) if case_id is None else (" AND case_id = ?", (case_id,))
        answers = defaultdict(list)
        for row in self._db.execute(f"SELECT * FROM answers WHERE 1{only} ORDER BY id", key):
            answers[row["case_id"]].append(
                Answer(row["reviewer"], row["action"], row["reason"], row["answered_at"])
            )
        rows = self._db.execute(
            "SELECT * FROM draws LEFT JOIN decisions USING (case_id)"
            f" LEFT JOIN skips USING (case_id) WHERE selected{only} ORDER BY position",
            key,
        )
        return [
            _Case(
                position=row["position"],
                case_id=row["case_id"],
                deadline=row["deadline"],
                second=bool(row["second"]),
                program=row["action"],
                facts=json.loads(row["facts"] or "{}"),
                skipped=row["skipped_at"] is not None,
                answers=tuple(answers[row["case_id"]]),
            )
            for row in rows
        ]

    def _store_answer(self, case_id: str, reviewer: str, action: Action, reason: str) -> None:
        _check_action(action)
        self._write(
            "INSERT INTO answers (case_id, reviewer, action, reason, answered_at)"
            " VALUES (?, ?, ?, ?, ?)",
            *(case_id, reviewer, action, _check_reason(reason), self._clock()),
        )

    def _one(self, query: str, *values: Json) -> sqlite3.Row | None:
        return self._db.execute(query, values).fetchone()

    def _write(self, query: str, *values: Json) -> None:
        with self._db:
            self._db.execute(query, values)


def _before_first_open(cases: list[_Case], now: float) -> list[_Case]:
    """Cases whose fate is settled, up to the first one that can still receive an answer."""
    first = next((i for i, case in enumerate(cases) if case.is_open(now)), len(cases))
    return cases[:first]


def _check_action(action: str) -> None:
    if action not in get_args(Action):
        raise ValueError(f"unknown action: {action}")


def _check_reason(reason: str) -> str:
    reason = reason.strip()
    if not 1 <= len(reason) <= 200:
        raise ValueError("a reason of 1 to 200 characters is needed")
    return reason
