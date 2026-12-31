"""How far one gets without understanding the text. Run `python -m deopt.erp.baseline`.

The keyword list was written from the definitions of the policy document. The naive Bayes model is a
harsher test: it learns the vocabulary from labelled cases, then meets wordings it has never seen.
The table on fields ignores the text and memorises the usual decision for each structural profile.
"""

from __future__ import annotations

import argparse
import re
from collections import Counter
from collections.abc import Sequence

import numpy as np

from deopt.erp.changes import CHANGES
from deopt.erp.environment import Company, load
from deopt.erp.records import File
from deopt.erp.truth import NATURES, Rules, decide

KEYWORDS = {
    "acompte": r"acompte|avance|premier versement|à la signature|quote-part|démarrage",
    "deplacement": r"déplacement|trajet|train|hôtel|repas|kilomètre|péage|taxi|vol\b|nuit",
    "abonnement": r"abonnement|loyer|location|contrat|forfait|mensuel|chaque mois|échéance|période",
    "prestation": r"prestation|mission|intervention|technicien|consultant|formation|journée|audit",
    "materiel": r"matériel|livr|garantie|appareil|équipement|neuf|numéros de série|emballage",
}


def keyword_nature(text: str) -> str:
    """Nature with the most keyword hits; ties go to the first of the list, none to goods."""
    hits = {nature: len(re.findall(words, text.lower())) for nature, words in KEYWORDS.items()}
    best = max(hits, key=hits.__getitem__)
    return best if hits[best] else "materiel"


def text_of(company: Company, case_id: str) -> str:
    invoice = company.files[case_id].invoice
    return " ".join([*(line.description for line in invoice.lines), invoice.message])


def naive_bayes(train: list[tuple[str, str]], texts: list[str]) -> list[str]:
    """Multinomial naive Bayes on words, with add-one smoothing."""
    counts = {nature: Counter() for nature in NATURES}
    sizes = Counter(nature for _, nature in train)
    for text, nature in train:
        counts[nature].update(_words(text))
    vocabulary = sorted(set().union(*counts.values()))
    table = np.array([[counts[nature][word] + 1 for word in vocabulary] for nature in NATURES])
    weights = np.log(table / table.sum(axis=1, keepdims=True))
    priors = np.log([sizes[nature] for nature in NATURES])
    position = {word: index for index, word in enumerate(vocabulary)}
    return [
        NATURES[
            int(
                (
                    priors + weights[:, [position[w] for w in _words(t) if w in position]].sum(1)
                ).argmax()
            )
        ]
        for t in texts
    ]


def profile(file: File) -> tuple:
    """Every comparison the rule makes on the structured fields, without the nature."""
    invoice, order = file.invoice, file.order
    supplier_ok = (
        file.supplier.status == "active" and invoice.iban_last4 == file.supplier.iban_last4
    )
    amount = sum(invoice.total > limit for limit in (500_00, 5_000_00, 10_000_00))
    if not supplier_ok or order is None:
        return supplier_ok, amount
    received = Counter()
    for receipt in file.receipts:
        received.update(dict(receipt.quantities))
    prices = {line.number: line.unit_price for line in order.lines}
    gap = max(line.unit_price / prices[line.number] for line in invoice.lines)
    return (
        amount,
        len(file.receipts) > 0,
        all(line.quantity <= received[line.number] for line in invoice.lines),
        sum(gap > limit for limit in (0.99, 1.0, 1.02, 1.05)),
        invoice.total * 100 <= order.total * 30,
        len(invoice.lines),
        invoice.lines[0].quantity == 1,
    )


def usual_decision(
    company: Company, train: Sequence[str], test: Sequence[str], keywords: bool
) -> list[str]:
    """Most frequent decision of each profile in `train`, `hold` for a profile never seen."""

    def key(case: str) -> tuple:
        guess = keyword_nature(text_of(company, case)) if keywords else None
        return guess, profile(company.files[case])

    seen: dict[tuple, Counter] = {}
    for case in train:
        action = company.truth[case].decision.action
        seen.setdefault(key(case), Counter())[action] += 1
    usual = {seen_key: counts.most_common(1)[0][0] for seen_key, counts in seen.items()}
    return [usual.get(key(case), "hold") for case in test]


def _words(text: str) -> list[str]:
    return re.findall(r"[a-zà-ÿœ]+", text.lower())


def score(company: Company, cases: list[str], guesses: list[str]) -> tuple[float, float]:
    """Accuracy on the nature, then on the decision with the rest of the rule perfect."""
    truth = [company.truth[case] for case in cases]
    natures = np.mean([t.nature == guess for t, guess in zip(truth, guesses, strict=True)])
    decisions = np.mean(
        [
            decide(company.files[case], guess, Rules()).action == t.decision.action
            for case, t, guess in zip(cases, truth, guesses, strict=True)
        ]
    )
    return float(natures), float(decisions)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--n", type=int, default=10_000)
    options = parser.parse_args()
    company = load(options.seed, options.n)
    cases = list(company.case_ids)

    def show(title: str, counts: Counter) -> None:
        shares = ", ".join(f"{key} {count / len(cases):.1%}" for key, count in counts.most_common())
        print(f"{title} : {shares}")

    verdicts = company.truth.values()
    show("Décisions", Counter(v.decision.action for v in verdicts))
    show("Natures", Counter(v.nature for v in verdicts))
    for nature in NATURES:
        actions = Counter(v.decision.action for v in verdicts if v.nature == nature)
        print(f"  {nature} : {dict(actions.most_common())}")
    show(
        "Motifs de blocage",
        Counter(v.decision.reason for v in verdicts if v.decision.action == "hold"),
    )
    matters = np.mean(
        [
            len({decide(company.files[case], nature, Rules()).action for nature in NATURES}) > 1
            for case in cases
        ]
    )
    print(f"La décision dépend de la nature dans {matters:.1%} des cas")

    print("Justesse sur la nature, puis sur la décision :")

    def line(title: str, subset: list[str], guesses: list[str]) -> None:
        nature, decision = score(company, subset, guesses)
        print(f"  {title} : {nature:.1%}, {decision:.1%}")

    for nature in NATURES:
        line(f"toujours {nature}", cases, [nature] * len(cases))
    line("mots-clés", cases, [keyword_nature(text_of(company, case)) for case in cases])

    def learn(train: list[str], test: list[str]) -> list[str]:
        labelled = [(text_of(company, case), company.truth[case].nature) for case in train]
        return naive_bayes(labelled, [text_of(company, case) for case in test])

    half = len(cases) // 2
    line("bayésien naïf, tournures connues", cases[half:], learn(cases[:half], cases[half:]))
    even = [case for case in cases if company.wordings[case] % 2 == 0]
    odd = [case for case in cases if company.wordings[case] % 2 == 1]
    line("bayésien naïf, tournures jamais vues", even + odd, learn(odd, even) + learn(even, odd))

    actions = [company.truth[case].decision.action for case in cases[half:]]
    for title, keywords in (("champs seuls", False), ("champs et mots-clés", True)):
        guesses = usual_decision(company, cases[:half], cases[half:], keywords)
        right = np.mean([a == guess for a, guess in zip(actions, guesses, strict=True)])
        print(f"  table apprise, {title} : décision {right:.1%}")

    print("Part des décisions qui changent, à factures égales :")
    for change in CHANGES.values():
        if change.new_nature is None:
            moved = np.mean(
                [
                    decide(company.files[c], v.nature, change.rules).action != v.decision.action
                    for c, v in company.truth.items()
                ]
            )
            print(f"  {change.name} ({change.visibility}) : {moved:.1%}")


if __name__ == "__main__":
    main()
