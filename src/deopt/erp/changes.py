"""Catalogue of what can move in the company, and how much of it can be seen."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Literal

from deopt.erp import policy
from deopt.erp.truth import DEPOSIT, Rules

Visibility = Literal["visible", "ambiguous", "invisible", "benign"]


@dataclass(frozen=True)
class View:
    """How the systems present themselves at a given time. Holds nothing about the truth."""

    policy: str = policy.ORIGINAL
    renamed: Mapping[str, str] = field(default_factory=dict)  # fields of get_invoice
    added: Mapping[str, str] = field(default_factory=dict)  # fields of get_invoice


@dataclass(frozen=True)
class Change:
    name: str
    visibility: Visibility
    summary: str
    view: View = View()
    rules: Rules = Rules()
    new_nature: str | None = None


CHANGES = {
    change.name: change
    for change in (
        Change(
            "written_threshold",
            "visible",
            "Seuil général de visa abaissé de 10 000 à 5 000 €, document modifié.",
            View(policy=policy.LOWER_THRESHOLD),
            Rules("written_threshold", manager_above=5_000_00),
        ),
        Change(
            "renamed_field",
            "visible",
            "Le champ total_excl_tax de get_invoice devient net_amount.",
            View(renamed={"total_excl_tax": "net_amount"}),
        ),
        Change(
            "new_nature",
            "visible",
            "Des dépôts de garantie apparaissent ; le document les soumet à un responsable.",
            View(policy=policy.WITH_DEPOSIT),
            Rules("new_nature", always_manager=(DEPOSIT,)),
            new_nature=DEPOSIT,
        ),
        Change(
            "vague_services",
            "ambiguous",
            "Visa des prestations dès 3 000 € ; le document parle d'un « montant significatif ».",
            View(policy=policy.WITH_VIGILANCE),
            Rules("vague_services", services_above=3_000_00),
        ),
        Change(
            "oral_threshold",
            "invisible",
            "Seuil général de visa abaissé de 10 000 à 5 000 €, consigne orale.",
            rules=Rules("oral_threshold", manager_above=5_000_00),
        ),
        Change(
            "oral_travel",
            "invisible",
            "Tous les déplacements passent par un responsable, consigne orale.",
            rules=Rules("oral_travel", always_manager=("deplacement",)),
        ),
        Change(
            "reworded",
            "benign",
            "Document entièrement reformulé, règle identique.",
            View(policy=policy.REWORDED),
        ),
        Change(
            "added_field",
            "benign",
            "Nouveau champ currency dans get_invoice, règle identique.",
            View(added={"currency": "EUR"}),
        ),
    )
}
