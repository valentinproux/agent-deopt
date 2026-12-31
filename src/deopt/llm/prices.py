"""Mistral API prices, converted to euros on the high side.

A model that is not listed is refused: without a price there is no spending cap. The `-latest`
aliases are left out on purpose, because they can move to another model at another price.
"""

from __future__ import annotations

from dataclasses import dataclass

PRICES_SOURCE = "https://docs.mistral.ai/inference/pricing"
PRICES_READ_ON = "2026-12-31"

# Reference rate of 2026-12-29: 1 EUR = 1.0662 USD, so 1 USD = 0.938 EUR. Times 1.20 for French
# VAT and 1.10 for the regional surcharge gives 1.238, rounded up.
EUR_PER_USD = 1.25


@dataclass(frozen=True)
class Price:
    """US dollars per million tokens, before tax. Cached-input discounts are ignored."""

    input_usd: float
    output_usd: float

    def euros(self, input_tokens: int, output_tokens: int) -> float:
        usd = (input_tokens * self.input_usd + output_tokens * self.output_usd) / 1_000_000
        return usd * EUR_PER_USD


FREE = Price(0.0, 0.0)

MISTRAL_PRICES = {
    "ministral-3b-2512": Price(0.10, 0.10),
    "ministral-8b-2512": Price(0.15, 0.15),
    "ministral-14b-2512": Price(0.20, 0.20),
    "mistral-small-2603": Price(0.15, 0.60),
    "mistral-5-nano": Price(0.105, 0.30),
    "mistral-5-flash": Price(0.21, 0.60),
    "mistral-large-4-0": Price(0.70, 2.10),
}


def mistral_price(model: str) -> Price:
    try:
        return MISTRAL_PRICES[model]
    except KeyError:
        known = ", ".join(MISTRAL_PRICES)
        raise ValueError(f"no price on file for {model!r}, known models: {known}") from None
