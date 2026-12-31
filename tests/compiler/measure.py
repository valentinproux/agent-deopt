"""Accuracy against the number of traces and their noise, on the toy company.

uv run python tests/compiler/measure.py
"""

from __future__ import annotations

from statistics import mean

from toy_company import (
    LABELS,
    TOOLS,
    Company,
    KeywordClassifier,
    add_noise,
    case_ids,
    traces,
)

from deopt.compiler import CompilationError, Program, ProgramExecutor, TextLabel, compile_traces

HELD_OUT = 1_000
SEEDS = range(5)
MESSAGE = TextLabel("message", ("get_invoice.message",), LABELS)


def score(program: Program, company: Company, start: int, count: int) -> tuple[float, float]:
    """Accuracy among decided cases, and share of cases handed to the agent."""
    executor = ProgramExecutor(program, KeywordClassifier())
    right = decided = 0
    for case_id in case_ids(start, count):
        decision = executor.run(case_id, company.environment(case_id)).decision
        if decision is not None:
            decided += 1
            right += decision.action == company.truth(case_id)
    return right / max(1, decided), 1 - decided / count


def main() -> None:
    print("| Règle | Traces | Décisions fausses | Justesse (min) | Laissé à l'agent | Règles |")
    print("|---|---|---|---|---|---|")
    for disputes in (False, True):
        for count in (50, 100, 200, 500, 1_000):
            for errors in (0.0, 0.05):
                rows = []
                for seed in SEEDS:
                    company = Company(seed, disputes)
                    noisy = add_noise(traces(company, count), company, errors, seed)
                    texts = [MESSAGE] if disputes else []
                    try:
                        program = compile_traces(noisy, TOOLS, texts, KeywordClassifier())
                    except CompilationError as error:
                        print(f"refus ({count} traces, graine {seed}) : {error}")
                        continue
                    rows.append((*score(program, company, 10_000, HELD_OUT), len(program.rules)))
                if rows:
                    right, left, size = zip(*rows, strict=True)
                    print(
                        f"| {'avec texte' if disputes else 'champs'} | {count} | {errors:.0%} "
                        f"| {mean(right):.1%} ({min(right):.1%}) | {mean(left):.1%} "
                        f"| {mean(size):.0f} |"
                    )


if __name__ == "__main__":
    main()
