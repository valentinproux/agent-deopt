"""Results in French Markdown: the verdict, then the errors one by one."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from statistics import mean

from deopt.contracts import ToolCall, Trace, Usage
from deopt.erp import Company
from deopt.erp.records import File, Line
from deopt.erp.truth import NATURES, Rules, decide
from deopt.study2.sample import Sample
from deopt.study2.scoring import Score, Tally, floor

ACTIONS = ("pay", "hold", "manager")


def needed(total: int, target: float) -> int:
    """Fewest right answers whose lower bound beats `target`, `total + 1` if none does."""
    return next((k for k in range(total + 1) if Tally(k, total).lower_bound > target), total + 1)


def passes(result: Score, others: Mapping[str, Score]) -> bool:
    return result.overall.lower_bound > floor(others)


def summary(
    sample: Sample,
    traces: Sequence[Trace],
    result: Score,
    others: Mapping[str, Score],
    is_test: bool,
    warning: str | None = None,
) -> str:
    target = floor(others)
    overall = result.overall
    minimum = needed(overall.total, target)
    if is_test:
        verdict = "**PASSE**" if passes(result, others) else "**NE PASSE PAS**"
        verdict += f" (il fallait {minimum} bonnes décisions sur {overall.total})"
    else:
        verdict = "aucun, ce sont les factures de réglage. La porte se juge sur le jeu de test."
    parts = [
        f"# Étape A : {traces[0].model}, jeu {'de test' if is_test else 'de réglage'}",
        f"Verdict : {verdict}",
    ]
    if warning:
        parts.append(f"> **Attention.** {warning}")
    parts += [
        f"- Factures traitées : {len(traces)} sur {len(sample.cases)}\n"
        f"- Justesse : {_percent(overall.rate)} ({overall.right} sur {overall.total})\n"
        f"- Borne basse à 95 % : {_percent(overall.lower_bound)}, "
        f"plancher à dépasser : {_percent(target)}\n"
        f"- Sans décision : {result.undecided} (comptées fausses)\n"
        f"- **Payées alors qu'il fallait bloquer : {len(result.paid_wrongly)}, "
        f"soit {_euros(result.paid_wrongly_eur)} hors taxes**\n"
        f"- Payées sans le visa exigé : {result.confusion.get(('manager', 'pay'), 0)}",
        "## Par bonne action et par nature",
        _tallies("Bonne action", result.by_action),
        _tallies("Nature", result.by_nature),
        "Peu de factures par ligne : à lire comme des pistes, pas comme des mesures.",
        "## Confusion",
        _table(
            ("À faire \\ choisi", *ACTIONS, "sans décision"),
            [
                (right, *(result.confusion.get((right, chosen), 0) for chosen in (*ACTIONS, None)))
                for right in ACTIONS
            ],
        ),
        "## Sans comprendre le texte, sur les mêmes factures",
        _table(
            ("Méthode", "Justesse", "Payées au lieu de bloquées", "Euros", "Gagnées", "Perdues"),
            [
                _method("**Agent**", result, "–", "–"),
                *(
                    _method(
                        title,
                        other,
                        len(result.right_cases - other.right_cases),
                        len(other.right_cases - result.right_cases),
                    )
                    for title, other in others.items()
                ),
            ],
        ),
        "Gagnées : factures où l'agent a raison et la méthode tort. Perdues : l'inverse. Le "
        "plancher vient de ces mêmes factures, il est donc bruité lui aussi.",
        "## Consommation par facture",
        _consumption([trace.usage for trace in traces]),
    ]
    return "\n\n".join(parts) + "\n"


def errors(company: Company, traces: Sequence[Trace], is_test: bool) -> str:
    """Every wrong or missing decision, serious ones first, with what the agent looked at."""
    wrong = [
        trace
        for trace in traces
        if trace.decision is None
        or trace.decision.action != company.truth[trace.case_id].decision.action
    ]
    wrong.sort(key=lambda trace: not _paid_wrongly(company, trace))
    parts = [f"# Erreurs : {len(wrong)} sur {len(traces)} factures"]
    if is_test:
        parts.append(
            "> **Jeu de test.** À lire pour comprendre et publier, jamais pour retoucher la "
            "consigne ou le code : le verdict ne vaudrait plus rien. Régler sur l'autre jeu."
        )
    parts += [_error(company, trace) for trace in wrong]
    return "\n\n".join(parts) + "\n"


def _error(company: Company, trace: Trace) -> str:
    file, verdict = company.files[trace.case_id], company.truth[trace.case_id]
    chosen = trace.decision.action if trace.decision else "aucune décision"
    title = f"## {trace.case_id} : {chosen} au lieu de {verdict.decision.action}"
    if _paid_wrongly(company, trace):
        title += f" (grave, {_euros(file.invoice.total / 100)})"
    right = verdict.decision
    parts = [
        title,
        _file(file),
        f"**Vérité** : {right.action}, nature {verdict.nature}. {right.reason}.",
        f"**Raison de l'agent** : {_line(trace.decision.reason) if trace.decision else 'aucune'}",
    ]
    if trace.decision:
        natures = [n for n in NATURES if decide(file, n, Rules()).action == trace.decision.action]
        parts.append(
            f"**Sa décision serait juste pour** : {', '.join(natures) or 'aucune nature'}. "
            + (
                "L'erreur peut venir de la nature."
                if natures
                else "L'erreur vient donc du reste du contrôle, pas de la nature."
            )
        )
    looked_up = "\n".join(f"{i}. {_call(call)}" for i, call in enumerate(trace.calls, start=1))
    parts.append(f"**Consulté** ({trace.usage.model_calls} tours)\n\n{looked_up or 'rien'}")
    missing = _missing(file, trace)
    if missing:
        parts.append(f"**Jamais obtenu** : {', '.join(missing)}")
    return "\n\n".join(parts)


def _file(file: File) -> str:
    invoice, order, supplier = file.invoice, file.order, file.supplier
    rows = [
        f"- Fournisseur : {supplier.name}, {supplier.status}, compte {supplier.iban_last4} "
        f"(sur la facture : {invoice.iban_last4})",
        f"- Facture, {_euros(invoice.total / 100)} hors taxes : {_lines(invoice.lines)}",
        f"- Message : « {_line(invoice.message)} »",
        f"- Commande, {_euros(order.total / 100)} : {_lines(order.lines)}"
        if order
        else "- Commande : aucune",
    ]
    for receipt in file.receipts:
        quantities = ", ".join(f"ligne {line} : {count}" for line, count in receipt.quantities)
        rows.append(f"- Réception du {receipt.received_on} : {quantities}")
    if not file.receipts:
        rows.append("- Réception : aucune")
    return "\n".join(rows)


def _missing(file: File, trace: Trace) -> list[str]:
    useful = ["get_invoice", "read_policy", "get_supplier"]
    if file.order:
        useful += ["get_purchase_order", "get_receipts"]
    answered = {call.name for call in trace.calls if "error" not in call.result}
    return [name for name in useful if name not in answered]


def _paid_wrongly(company: Company, trace: Trace) -> bool:
    paid = trace.decision is not None and trace.decision.action == "pay"
    return paid and company.truth[trace.case_id].decision.action == "hold"


def _call(call: ToolCall) -> str:
    arguments = ", ".join(_line(str(value)) for value in call.arguments.values())
    problem = f" → erreur : {_line(call.result['error'])}" if "error" in call.result else ""
    return f"`{call.name}` {arguments}{problem}"


def _lines(lines: Sequence[Line]) -> str:
    return " ; ".join(
        f"{line.quantity} × {line.description} à {_euros(line.unit_price / 100)}" for line in lines
    )


def _method(title: str, s: Score, won: object, lost: object) -> tuple[object, ...]:
    paid = len(s.paid_wrongly), _euros(s.paid_wrongly_eur)
    return title, _percent(s.overall.rate), *paid, won, lost


def _tallies(title: str, tallies: Mapping[str, Tally]) -> str:
    return _table(
        (title, "Justes", "Justesse", "Borne basse"),
        [
            (name, f"{t.right} sur {t.total}", _percent(t.rate), _percent(t.lower_bound))
            for name, t in tallies.items()
        ],
    )


def _consumption(usages: Sequence[Usage]) -> str:
    columns = {
        "Tours de modèle": [usage.model_calls for usage in usages],
        "Jetons lus": [usage.input_tokens for usage in usages],
        "Jetons écrits": [usage.output_tokens for usage in usages],
    }
    rows = [
        (name, _number(mean(v), 1), _number(max(v)), _number(sum(v))) for name, v in columns.items()
    ]
    euros = [usage.euros for usage in usages]
    rows.append(("Euros", _number(mean(euros), 4), _number(max(euros), 4), _number(sum(euros), 2)))
    return _table(("", "Moyenne", "Maximum", "Total"), rows)


def _table(header: Sequence[object], rows: Sequence[Sequence[object]]) -> str:
    lines = [header, ["---"] * len(header), *rows]
    return "\n".join("| " + " | ".join(map(str, line)) + " |" for line in lines)


def _line(text: str) -> str:
    """One line, so that a model's answer cannot break the layout."""
    return " ".join(text.split())


def _number(value: float, decimals: int = 0) -> str:
    return f"{value:,.{decimals}f}".replace(",", " ").replace(".", ",")


def _percent(share: float) -> str:
    return f"{_number(100 * share, 1)} %"


def _euros(amount: float) -> str:
    return f"{_number(amount, 2)} €"
