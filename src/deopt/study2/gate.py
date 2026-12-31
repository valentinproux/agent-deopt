"""Step A of study 2: is the reference agent reliable enough to arbitrate?

uv run python -m deopt.study2.gate --limit 3       # does everything work?
uv run python -m deopt.study2.gate                 # the 30 tuning invoices
uv run python -m deopt.study2.gate --use-test-set  # the verdict, recorded in results/etude2/

The model comes from the environment, see .env.example. Run the same command again to resume.
"""

from __future__ import annotations

import argparse
import re
import sys
import time
from collections.abc import Sequence
from pathlib import Path

from deopt.agent import Agent, run_batch
from deopt.contracts import Environment
from deopt.llm import ChatModel, LLMError, Message, model_from_env
from deopt.llm.prices import MISTRAL_PRICES
from deopt.study2 import ledger
from deopt.study2.report import errors, passes, summary
from deopt.study2.sample import draw
from deopt.study2.scoring import baselines, score

RUNS = Path("runs/etude2")
# The longest file of the sample, read in full, weighs about 8 kB with the tools. This leaves room
# for the model's own text and its mistakes.
CONTEXT_TOKENS = 8_000


def check_context(model: ChatModel) -> None:
    """Refuse a local server that would silently cut the conversation, instructions first.

    A server that truncates reports fewer tokens than it was sent. Each word is at least one token.
    """
    if model.name in MISTRAL_PRICES:
        return
    text = "Réponds seulement OK. " + "mot " * (CONTEXT_TOKENS + 1_000)
    read = model.chat([Message("user", text)], []).usage.input_tokens
    if read < CONTEXT_TOKENS:
        raise ValueError(
            f"{model.name} n'a lu que {read} jetons sur plus de {CONTEXT_TOKENS} : son contexte "
            "est trop petit. Créer un modèle au contexte plus grand, sous un nouveau nom "
            "(docs/lancer-etude-2.md)."
        )


def run(model: ChatModel, use_test_set: bool = False, limit: int | None = None) -> Path:
    """Handle the missing invoices, write the two reports and return their folder."""
    split = "test" if use_test_set else "tuning"
    sample = draw(split)
    cases = sample.cases[:limit]
    # One folder per version of the code: traces of two different agents never mix.
    slug = re.sub(r"[^A-Za-z0-9.-]+", "-", model.name)
    folder = RUNS / split / f"{slug}-{ledger.code_fingerprint()}"
    if use_test_set:
        ledger.record("start", model.name)
    started = time.monotonic()

    def open_case(case_id: str) -> Environment:
        minutes = (time.monotonic() - started) / 60
        position = cases.index(case_id) + 1
        print(f"[{minutes:5.1f} min] {case_id}, {position} sur {len(cases)}", flush=True)
        return sample.company.environment(case_id)

    traces = run_batch(Agent(model), cases, open_case, folder / "traces.jsonl")

    decided = {trace.case_id: trace.decision and trace.decision.action for trace in traces}
    result, others = score(sample.company, decided), baselines(sample)
    warning = None
    if use_test_set:
        ledger.record(
            "end",
            model.name,
            right=result.overall.right,
            total=result.overall.total,
            passes=passes(result, sample),
        )
        versions = ledger.versions_tried(model.name)
        if versions > 1:
            warning = (
                f"Ce modèle a vu le jeu de test avec {versions} versions différentes du code ou de "
                f"la consigne ({ledger.LEDGER}). Si l'une a été choisie d'après l'autre, "
                "ce verdict est trop optimiste."
            )
    text = summary(sample, traces, result, others, use_test_set, warning)
    (folder / "rapport.md").write_text(text, "utf-8")
    (folder / "erreurs.md").write_text(errors(sample.company, traces, use_test_set), "utf-8")
    print(f"\n{text}\nRapport et erreurs : {folder}")
    return folder


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m deopt.study2.gate", description=__doc__)
    parser.formatter_class = argparse.RawDescriptionHelpFormatter
    parser.add_argument("--limit", type=int, help="only the first tuning invoices")
    parser.add_argument(
        "--use-test-set",
        action="store_true",
        help="the 100 protected invoices, once tuning is over; every use is recorded",
    )
    args = parser.parse_args(argv)
    if args.limit is not None and (args.use_test_set or args.limit < 1):
        parser.error("--limit takes a positive number and only applies to the tuning invoices")
    try:
        model = model_from_env()
        check_context(model)
    except ValueError as error:
        sys.exit(f"Réglage à corriger : {error}")
    except LLMError as error:
        sys.exit(f"Le modèle ne répond pas : {error}\nOllama est-il lancé, le modèle créé ?")
    try:
        run(model, args.use_test_set, args.limit)
    except LLMError as error:
        sys.exit(f"Arrêt : {error}\nLes factures finies sont gardées, relancer la même commande.")
    except KeyboardInterrupt:
        sys.exit("\nInterrompu. Les factures finies sont gardées, relancer la même commande.")


if __name__ == "__main__":
    main()
