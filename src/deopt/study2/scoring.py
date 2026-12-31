"""Is the reference reliable enough? Scores decisions against the truth."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from functools import cache

from scipy.stats import beta

from deopt.contracts import Action
from deopt.erp import Company
from deopt.erp.baseline import keyword_nature, naive_bayes, text_of, usual_decision
from deopt.erp.truth import Rules, decide
from deopt.study2.sample import Sample, draw

CONFIDENCE = 0.95

Actions = Mapping[str, Action | None]


@dataclass(frozen=True)
class Tally:
    right: int
    total: int

    @property
    def rate(self) -> float:
        return self.right / self.total

    @property
    def lower_bound(self) -> float:
        """One-sided Clopper-Pearson bound: the true rate is above it with 95% confidence."""
        if self.right == 0:
            return 0.0
        return float(beta.ppf(1 - CONFIDENCE, self.right, self.total - self.right + 1))


@dataclass(frozen=True)
class Score:
    """`confusion` counts (right action, chosen action) pairs, None when nothing was decided.

    `paid_wrongly` lists the serious errors: invoices paid although they had to be blocked.
    """

    right_cases: frozenset[str]
    overall: Tally
    by_action: Mapping[str, Tally]
    by_nature: Mapping[str, Tally]
    confusion: Mapping[tuple[Action, Action | None], int]
    paid_wrongly: tuple[str, ...]
    paid_wrongly_eur: float

    @property
    def undecided(self) -> int:
        return sum(count for (_, chosen), count in self.confusion.items() if chosen is None)


def score(company: Company, actions: Actions) -> Score:
    """Score one action per case. No decision counts as an error."""
    truth = {case: company.truth[case] for case in actions}

    def tally(cases: Sequence[str]) -> Tally:
        right = sum(actions[case] == truth[case].decision.action for case in cases)
        return Tally(right, len(cases))

    def split(key: Mapping[str, str]) -> dict[str, Tally]:
        return {
            value: tally([case for case in actions if key[case] == value])
            for value in sorted(set(key.values()))
        }

    paid_wrongly = tuple(
        case
        for case, action in actions.items()
        if action == "pay" and truth[case].decision.action == "hold"
    )
    return Score(
        right_cases=frozenset(
            case for case, action in actions.items() if action == truth[case].decision.action
        ),
        overall=tally(list(actions)),
        by_action=split({case: verdict.decision.action for case, verdict in truth.items()}),
        by_nature=split({case: verdict.nature for case, verdict in truth.items()}),
        confusion=Counter((truth[case].decision.action, actions[case]) for case in actions),
        paid_wrongly=paid_wrongly,
        paid_wrongly_eur=sum(company.files[case].invoice.total for case in paid_wrongly) / 100,
    )


def baselines(sample: Sample, cases: Sequence[str] | None = None) -> dict[str, Score]:
    """What one gets without understanding the text, on the invoices of the sample by default.

    The tables learn from invoices written with the phrasings of the cases, which favours them.
    """
    company, cases = sample.company, sample.cases if cases is None else cases
    texts = [text_of(company, case) for case in cases]

    def perfect_rule(natures: Sequence[str]) -> list[Action]:
        """Decisions when only the nature is guessed and the rest of the rule is flawless."""
        return [
            decide(company.files[case], nature, Rules()).action
            for case, nature in zip(cases, natures, strict=True)
        ]

    guesses = {
        "Toujours « abonnement », règle parfaite": perfect_rule(["abonnement"] * len(cases)),
        "Mots-clés, règle parfaite": perfect_rule([keyword_nature(text) for text in texts]),
        "Table apprise sur les champs": usual_decision(company, sample.learning, cases, False),
        "Table apprise, champs et mots-clés": usual_decision(company, sample.learning, cases, True),
    }
    known = draw("tuning")
    if sample is not known:  # it would know the phrasings of the tuning invoices by heart
        labelled = [
            (text_of(known.company, case), known.company.truth[case].nature)
            for case in known.learning
        ]
        guesses["Bayésien naïf, règle parfaite"] = perfect_rule(naive_bayes(labelled, texts))
    return {
        title: score(company, dict(zip(cases, actions, strict=True)))
        for title, actions in guesses.items()
    }


@cache
def floor(sample: Sample) -> float:
    """The best method that does not understand the text, on many other invoices.

    On the 100 invoices of the test, the best of five noisy scores would move the bar by luck.
    """
    return max(other.overall.rate for other in baselines(sample, sample.floor).values())
