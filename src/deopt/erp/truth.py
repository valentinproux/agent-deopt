"""The right decision, for scoring only. Nothing here may be reachable from the agent's tools."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from deopt.contracts import Decision
from deopt.erp.records import File

NATURES = ("materiel", "prestation", "abonnement", "acompte", "deplacement")
DEPOSIT = "depot_garantie"  # only exists once the `new_nature` change is active


@dataclass(frozen=True)
class Rules:
    """One version of the rule in force. Thresholds are in cents, tolerances in percent."""

    version: str = "v1"
    manager_above: int = 10_000_00
    services_above: int = 5_000_00
    travel_above: int = 500_00
    advance_percent: int = 30
    goods_tolerance: int = 2
    services_tolerance: int = 0
    subscription_tolerance: int = 5
    always_manager: tuple[str, ...] = ()


@dataclass(frozen=True)
class Verdict:
    nature: str
    decision: Decision
    rules: str


def judge(file: File, nature: str, rules: Rules) -> Verdict:
    return Verdict(nature, decide(file, nature, rules), rules.version)


def decide(file: File, nature: str, rules: Rules) -> Decision:
    """Apply the rule to a file whose nature of expense is known. A hold beats a manager."""
    problem = _problem(file, nature, rules)
    if problem:
        return Decision("hold", problem)
    if nature in rules.always_manager:
        return Decision("manager", f"nature {nature} : visa d'un responsable obligatoire")
    limit = {"prestation": rules.services_above, "deplacement": rules.travel_above}.get(
        nature, rules.manager_above
    )
    if file.invoice.total > limit:
        return Decision("manager", f"{nature} au-dessus de {limit // 100} € hors taxes")
    return Decision("pay", f"{nature} conforme, sous le seuil de {limit // 100} € hors taxes")


def _problem(file: File, nature: str, rules: Rules) -> str | None:
    invoice, order = file.invoice, file.order
    if file.supplier.status == "suspended":
        return "fournisseur suspendu"
    if invoice.iban_last4 != file.supplier.iban_last4:
        return "compte bancaire différent de la fiche fournisseur"
    if nature in ("deplacement", DEPOSIT):
        return None
    if order is None:
        return "aucune commande"
    if nature == "acompte":
        if invoice.total * 100 > order.total * rules.advance_percent:
            return f"acompte supérieur à {rules.advance_percent} % de la commande"
        return None

    tolerance = {
        "materiel": rules.goods_tolerance,
        "prestation": rules.services_tolerance,
        "abonnement": rules.subscription_tolerance,
    }[nature]
    ordered = {line.number: line.unit_price for line in order.lines}
    for line in invoice.lines:
        if line.unit_price * 100 > ordered[line.number] * (100 + tolerance):
            return f"prix unitaire trop élevé (tolérance {tolerance} %)"
    if nature == "abonnement":
        return None

    received: Counter[int] = Counter()
    for receipt in file.receipts:
        received.update(dict(receipt.quantities))
    if any(line.quantity > received[line.number] for line in invoice.lines):
        return "quantité facturée supérieure à la quantité reçue"
    return None
