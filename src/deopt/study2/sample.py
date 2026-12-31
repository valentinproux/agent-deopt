"""Which invoices step A uses. The only place that knows how they are drawn."""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache
from typing import Literal

from deopt.erp import Company, load

Split = Literal["tuning", "test"]

SEED = 20
TUNING_CASES = 30
TEST_CASES = 100
LEARNING_CASES = 5_000


@dataclass(frozen=True)
class Sample:
    """`learning` feeds the methods that need labelled cases. It never overlaps `cases`."""

    company: Company
    cases: tuple[str, ...]
    learning: tuple[str, ...]


@cache
def draw(split: Split) -> Sample:
    """Tuning and test have their own invoices and their own phrasings, "train" and "test"."""
    reserved = TUNING_CASES + TEST_CASES
    wordings = "train" if split == "tuning" else "test"
    company = load(SEED, reserved + LEARNING_CASES, wordings=wordings)
    ids = company.case_ids
    cases = ids[:TUNING_CASES] if split == "tuning" else ids[TUNING_CASES:reserved]
    return Sample(company, cases, ids[reserved:])
