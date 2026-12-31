"""Estimate what a campaign would cost. Never contacts a model.

uv run python -m deopt.agent --cases 200 --model ministral-8b-2512
uv run python -m deopt.agent --cases 200 --model ministral-8b-2512 --pilot runs/pilot.jsonl
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from pathlib import Path
from statistics import mean

from deopt.agent.traces import read_traces
from deopt.llm import budget_from_env
from deopt.llm.prices import EUR_PER_USD, MISTRAL_PRICES, PRICES_READ_ON, mistral_price


def tokens_per_case(turns: int, prompt: int, result: int, reply: int) -> tuple[int, int]:
    """Input and output tokens of one case. Each turn sends the whole conversation again."""
    history = (result + reply) * turns * (turns - 1) // 2
    return turns * prompt + history, turns * reply


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m deopt.agent", description=__doc__)
    parser.formatter_class = argparse.RawDescriptionHelpFormatter
    parser.add_argument("--cases", type=int, required=True)
    parser.add_argument("--model", choices=MISTRAL_PRICES, required=True)
    parser.add_argument("--pilot", type=Path, help="traces to measure tokens from")
    guess = parser.add_argument_group("assumptions, used without --pilot")
    guess.add_argument("--turns", type=int, default=7, help="model calls per case")
    guess.add_argument("--prompt", type=int, default=1200, help="tokens of instructions and tools")
    guess.add_argument("--result", type=int, default=300, help="tokens per tool result")
    guess.add_argument("--reply", type=int, default=100, help="tokens per model reply")
    args = parser.parse_args(argv)

    if args.pilot:
        usages = [trace.usage for trace in read_traces(args.pilot)]
        if not any(usage.input_tokens for usage in usages):
            parser.error(f"{args.pilot} holds no token count")
        tokens_in = mean(usage.input_tokens for usage in usages)
        tokens_out = mean(usage.output_tokens for usage in usages)
        origin = f"measured on {len(usages)} pilot cases"
    else:
        tokens_in, tokens_out = tokens_per_case(args.turns, args.prompt, args.result, args.reply)
        origin = "assumed, not measured"

    total = args.cases * mistral_price(args.model).euros(tokens_in, tokens_out)
    budget = budget_from_env()
    left = budget.cap_eur - budget.spent_eur()
    print(f"tokens per case: {tokens_in:.0f} in, {tokens_out:.0f} out ({origin})")
    print(f"{args.cases} cases on {args.model}: {total:.2f} euros")
    print(f"prices read on {PRICES_READ_ON}, 1 USD counted as {EUR_PER_USD} EUR, taxes included")
    print(f"budget left: {left:.2f} of {budget.cap_eur:.2f} euros")
    if total > left:
        print("this campaign would be stopped by the spending cap")


if __name__ == "__main__":
    main()
