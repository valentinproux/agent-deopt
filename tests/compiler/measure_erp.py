"""Accuracy of compiled programs on the invoice environment, traces with 1% of wrong decisions.

Programs learn on the `train` wordings and are scored on the `test` wordings.

uv run python tests/compiler/measure_erp.py --traces 1000
uv run python tests/compiler/measure_erp.py --traces 1000 --forced   # decide without abstaining
"""

from __future__ import annotations

import argparse
from statistics import mean

from erp_traces import (
    KeywordNature,
    PerfectClassifier,
    compile_company,
    judge,
    near_limit,
    score,
)

from deopt.compiler import Settings
from deopt.erp import load

SEEDS = (1, 2, 3)
HELD_OUT = 1_500


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--traces", type=int, default=1_000)
    parser.add_argument("--forced", action="store_true")
    options = parser.parse_args()
    agreement = 0.0 if options.forced else Settings().min_agreement
    rows: dict[str, list] = {}
    for seed in SEEDS:
        train = load(seed, options.traces, wordings="train")
        test = load(seed + 100, HELD_OUT, wordings="test")
        near = [case_id for case_id in test.case_ids if near_limit(test, case_id)]
        perfect = PerfectClassifier(train, test)
        for name, classifier, cited in (
            ("parfait", perfect, True),
            ("parfait, seuils appris seulement", perfect, False),
            ("mots-clés", KeywordNature(), True),
            ("aucun", None, True),
        ):
            settings = Settings(min_agreement=agreement, cited_thresholds=cited)
            program = compile_company(train, train.case_ids, classifier, seed, settings)
            verdicts = judge(program, test, test.case_ids, classifier)
            result = (*score(verdicts.values()), *score([verdicts[c] for c in near]))
            rows.setdefault(name, []).append((*result, len(near), len(program.rules)))
    print("| Traces | Classifieur | Justesse (min) | Laissé | Près d'un seuil (min) | Laissé |")
    print("|---|---|---|---|---|---|")
    for name, results in rows.items():
        right, left, near_right, near_left, *_ = zip(*results, strict=True)
        print(
            f"| {options.traces} | {name} | {mean(right):.1%} ({min(right):.1%}) "
            f"| {mean(left):.1%} | {mean(near_right):.1%} ({min(near_right):.1%}) "
            f"| {mean(near_left):.1%} |"
        )
    cases, sizes = zip(
        *(result[-2:] for results in rows.values() for result in results), strict=True
    )
    print(f"Dossiers près d'un seuil : {sum(cases) // len(rows)}. Règles : {sizes}")


if __name__ == "__main__":
    main()
