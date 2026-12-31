"""Accuracy of compiled programs on the invoice environment, traces with 1% of wrong decisions.

uv run python tests/compiler/measure_erp.py
uv run python tests/compiler/measure_erp.py --forced   # decide even where the traces disagree
"""

from __future__ import annotations

import argparse
from statistics import mean

from erp_traces import KeywordNature, PerfectClassifier, compile_company, score

from deopt.compiler import Settings
from deopt.erp import load

SEEDS = (1, 2, 3)
HELD_OUT = 1_000


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--forced", action="store_true")
    settings = Settings(min_agreement=0) if parser.parse_args().forced else Settings()
    print(
        "| Traces | Tournures du test | Classifieur | Justesse (min) | Laissé à l'agent | Règles |"
    )
    print("|---|---|---|---|---|---|")
    results: dict[tuple, list] = {}
    for seed in SEEDS:
        company = load(seed, 6_000)
        cases = company.case_ids
        even = [c for c in cases if company.wordings[c] % 2 == 0]
        odd = [c for c in cases if company.wordings[c] % 2 == 1]
        held_out = cases[-HELD_OUT:]
        splits = [(count, "connues", cases[:count], held_out) for count in (300, 1_000, 3_000)]
        splits.append((1_000, "nouvelles", even[:1_000], odd[-HELD_OUT:]))
        classifiers = {
            "parfait": PerfectClassifier(company),
            "mots-clés": KeywordNature(),
            "aucun": None,
        }
        for count, wordings, train, test in splits:
            for name, classifier in classifiers.items():
                program = compile_company(company, train, classifier, seed, settings)
                row = (*score(program, company, test, classifier), len(program.rules))
                results.setdefault((count, wordings, name), []).append(row)
    for key, rows in results.items():
        right, left, size = zip(*rows, strict=True)
        print(
            f"| {' | '.join(map(str, key))} | {mean(right):.1%} ({min(right):.1%}) "
            f"| {mean(left):.1%} | {mean(size):.0f} |"
        )


if __name__ == "__main__":
    main()
