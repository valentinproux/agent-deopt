"""The review page: a visitor re-checks invoices of `deopt.erp`, blind, and feeds the detector.

The visitor's decisions are real. The program and the colleague are simulated, see `_rule`.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from functools import cache
from typing import Any, Literal, get_args

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from demo.api.sessions import Sessions
from deopt.contracts import Action
from deopt.erp import Company, load
from deopt.review import Reveal, ReviewConfig, ReviewQueue, explain
from deopt.review.draw import draw

SEED, INVOICES = 0, 6_000
CONFIG = ReviewConfig(secret="demo", rate=0.05, second_rate=0.0)
PROGRAM_ERROR, COLLEAGUE_ERROR = 0.015, 0.02
SPOKEN = "oral_travel"  # every travel invoice goes to a manager, said aloud, written nowhere
VISITOR, COLLEAGUE = "visitor", "colleague"
SHOWN = 8

NATURES = {
    "materiel": "goods",
    "prestation": "service",
    "abonnement": "subscription",
    "acompte": "advance",
    "deplacement": "travel expenses",
}


@dataclass(frozen=True)
class ProgramDecision:
    action: Action
    nature: str  # what the program understood of the expense


Program = Callable[[str], ProgramDecision]  # the program's decision on one invoice


@cache
def company(told: bool) -> Company:
    """The same invoices before and after the spoken change. Only the right decisions differ."""
    return load(SEED, INVOICES, change=SPOKEN if told else None, at=0 if told else None)


def _rule(case_id: str, told: bool) -> ProgramDecision:
    """Stand-in for a compiled program, and the only place of the demo that reads the truth."""
    verdict = company(told).truth[case_id]
    return ProgramDecision(verdict.decision.action, NATURES[verdict.nature])


def _slip(action: Action, case_id: str, who: str, rate: float) -> Action:
    """Another action, for a fixed share of the invoices."""
    if draw("demo", case_id, who) >= rate:
        return action
    others = [a for a in get_args(Action) if a != action]
    return others[draw("demo", case_id, f"{who} choice") >= 0.5]


def simulated_program(case_id: str) -> ProgramDecision:
    """Applies the written policy, with a small share of errors."""
    right = _rule(case_id, told=False)
    return ProgramDecision(_slip(right.action, case_id, "program", PROGRAM_ERROR), right.nature)


class ReviewSession:
    def __init__(self, program: Program = simulated_program):
        self.queue = ReviewQueue(CONFIG)
        self.told = False
        self.current: str | None = None
        self.reveal: Reveal | None = None
        self.answered: list[tuple[str, str]] = []  # (invoice, who answered)
        self._program = program
        self._ids = iter(company(False).case_ids)
        self.open_next()

    def open_next(self) -> None:
        """Offer the next drawn invoice. The program runs over the stream until there is one."""
        self.reveal = None
        case = self.queue.next_case(VISITOR)
        while case is None and (case_id := next(self._ids, None)):
            drawn = self.queue.register(case_id)
            decision = self._program(case_id)
            invoice = self._read("get_invoice", case_id, invoice_id=case_id)
            facts = {"nature": decision.nature, "amount in euros": invoice["total_excl_tax"]}
            self.queue.record(case_id, decision.action, facts)
            if drawn:
                case = self.queue.next_case(VISITOR)
        self.current = case.case_id if case else None

    def answer(self, case_id: str, action: Action, reason: str) -> None:
        self._must_be_open(case_id)
        self.reveal = self.queue.answer(case_id, VISITOR, action, reason)
        self.answered.append((case_id, VISITOR))

    def skip(self, case_id: str, reason: str) -> None:
        self._must_be_open(case_id)
        self.queue.skip(case_id, VISITOR, reason)
        self.open_next()

    def ask_colleague(self, count: int) -> None:
        """A simulated person who knows the spoken rule takes the open invoice and the next ones."""
        if self.reveal:
            self.open_next()
        for _ in range(count):
            if self.current is None:
                break
            right = _rule(self.current, self.told).action
            action = _slip(right, self.current, COLLEAGUE, COLLEAGUE_ERROR)
            self.queue.answer(self.current, COLLEAGUE, action, "simulated")
            self.answered.append((self.current, COLLEAGUE))
            self.open_next()

    def view(self) -> dict:
        """What the page may know. Nothing about the open invoice comes from the program."""
        status = self.queue.status()
        return {
            "told": self.told,
            "file": self._file(self.current) if self.current else None,
            "reveal": self.reveal
            and {"program": self.reveal.program, "person": self.reveal.person},
            "answered": [
                {"case_id": case_id, "by": who, "program": seen.program, "person": seen.person}
                for case_id, who in reversed(self.answered[-SHOWN:])
                for seen in [self.queue.reveal(case_id, who)]
            ],
            "monitor": {
                "checked": status.drawn,
                "reviews": status.reviews,
                "disagreements": status.disagreements,
                "evidence": status.evidence,
                "threshold": status.threshold,
                "alarm_after": status.alarm and status.alarm.reviews,
                "missing": status.missing,
                "missing_rate": status.missing_rate,
                "warnings": status.warnings,
                "patterns": self._patterns() if status.alarm else [],
            },
        }

    def _patterns(self) -> list[dict]:
        return [
            {
                "sentence": p.sentence(),
                "fitting_agreements": p.fitting_agreements,
                "agreements": p.agreements,
                "closest_below": p.closest_below,
            }
            for p in explain(self.queue.readings())
        ]

    def _file(self, case_id: str) -> dict:
        invoice = self._read("get_invoice", case_id, invoice_id=case_id)
        order_id = invoice["order_id"]
        order = receipts = None
        if order_id:
            order = self._read("get_purchase_order", case_id, order_id=order_id)
            receipts = self._read("get_receipts", case_id, order_id=order_id)["receipts"]
        return {
            "case_id": case_id,
            "invoice": invoice,
            "order": order,
            "receipts": receipts,
            "supplier": self._read("get_supplier", case_id, supplier_id=invoice["supplier_id"]),
            "policy": self._read("read_policy", case_id),
        }

    def _read(self, tool: str, case_id: str, **arguments: str) -> dict:
        return company(self.told).environment(case_id).call(tool, arguments)

    def _must_be_open(self, case_id: str) -> None:
        if case_id != self.current or self.reveal:
            raise ValueError("This invoice is no longer the open one.")


class Answer(BaseModel):
    case_id: str
    action: Action
    reason: str = Field(min_length=1, max_length=200, pattern=r"\S")


class Skip(BaseModel):
    case_id: str
    reason: str = Field(min_length=1, max_length=200, pattern=r"\S")


class Colleague(BaseModel):
    count: int = Field(ge=1, le=25)


class RevealOut(BaseModel):
    program: Action
    person: Action


class Answered(RevealOut):
    case_id: str
    by: Literal["visitor", "colleague"]


class PatternOut(BaseModel):
    sentence: str
    fitting_agreements: int
    agreements: int
    closest_below: float | None


class Monitor(BaseModel):
    checked: int
    reviews: int
    disagreements: int
    evidence: float
    threshold: float
    alarm_after: int | None
    missing: int
    missing_rate: float
    warnings: list[str]
    patterns: list[PatternOut]


class ReviewOut(BaseModel):
    id: str
    told: bool
    file: dict[str, Any] | None  # outputs of the company's tools, as they are
    reveal: RevealOut | None
    answered: list[Answered]
    monitor: Monitor


router = APIRouter(prefix="/api/reviews")
sessions = Sessions()


def _find(key: str) -> ReviewSession:
    try:
        return sessions.get(key)
    except KeyError:
        raise HTTPException(404, "This review has expired. Start a new one.") from None


def _show(key: str, session: ReviewSession) -> ReviewOut:
    return ReviewOut(id=key, **session.view())


@router.post("", status_code=201)
async def create() -> ReviewOut:
    session = ReviewSession()
    return _show(sessions.add(session), session)


@router.get("/{key}")
async def read(key: str) -> ReviewOut:
    return _show(key, _find(key))


@router.post("/{key}/answer")
async def answer(key: str, body: Answer) -> ReviewOut:
    session = _find(key)
    try:
        session.answer(body.case_id, body.action, body.reason)
    except ValueError as error:
        raise HTTPException(409, str(error)) from None
    return _show(key, session)


@router.post("/{key}/skip")
async def skip(key: str, body: Skip) -> ReviewOut:
    session = _find(key)
    try:
        session.skip(body.case_id, body.reason)
    except ValueError as error:
        raise HTTPException(409, str(error)) from None
    return _show(key, session)


@router.post("/{key}/next")
async def open_next(key: str) -> ReviewOut:
    session = _find(key)
    if session.reveal:  # an open invoice must be answered or skipped, not left behind
        session.open_next()
    return _show(key, session)


@router.post("/{key}/tell")
async def tell(key: str) -> ReviewOut:
    session = _find(key)
    session.told = True
    return _show(key, session)


@router.post("/{key}/colleague")
async def ask_colleague(key: str, body: Colleague) -> ReviewOut:
    session = _find(key)
    session.ask_colleague(body.count)
    return _show(key, session)
