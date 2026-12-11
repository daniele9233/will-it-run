"""What one cloud answer costs, in dollars.

The providers do not return a price with a completion: they return the tokens that were
read and written. This module turns those tokens into money with the list prices the
providers publish, per million tokens. The figure is an estimate, never the bill: it is
shown with ``≈`` and the provider's own usage page stays the source of truth.

Local models are free: they run on this PC, and their spend is exactly zero rather than
unknown. A cloud model whose price is not in the table has ``None``, not a guess.
"""

from __future__ import annotations

from dataclasses import dataclass

from agentfit.cloud.providers import is_cloud, parse_key

# USD per million tokens: (input, output). Model-id prefixes, longest first, then the
# provider's family default. Reviewed 2026-12-08; a provider changes its prices without
# telling the models, so the interface marks every figure as an estimate.
PRICES: dict[str, tuple[tuple[str, float, float], ...]] = {
    "anthropic": (
        ("claude-opus", 15.0, 75.0),
        ("claude-sonnet", 3.0, 15.0),
        ("claude-haiku", 1.0, 5.0),
        ("claude-fable", 3.0, 15.0),
    ),
    "openai": (
        ("gpt-5.5-mini", 0.25, 2.0),
        ("gpt-5.5", 1.25, 10.0),
        ("gpt-5-mini", 0.25, 2.0),
        ("gpt-5", 1.25, 10.0),
        ("gpt-4.1", 2.0, 8.0),
        ("o4", 1.1, 4.4),
        ("o3", 2.0, 8.0),
    ),
    "deepseek": (
        ("deepseek-v4-pro", 0.6, 1.7),
        ("deepseek-v4", 0.28, 0.42),
        ("deepseek-chat", 0.28, 0.42),
        ("deepseek-reasoner", 0.28, 0.42),
    ),
    "gemini": (
        ("gemini-3.8-pro", 1.25, 10.0),
        ("gemini-3-pro", 1.25, 10.0),
        ("gemini-3.8-flash", 0.3, 2.5),
        ("gemini-3-flash", 0.3, 2.5),
        ("gemini-2.5-pro", 1.25, 10.0),
        ("gemini-2.5-flash", 0.3, 2.5),
    ),
}

# A model in a provider's list whose family has no row above: the provider's usual order.
DEFAULT_PRICES: dict[str, tuple[float, float]] = {
    "anthropic": (3.0, 15.0),
    "openai": (1.25, 10.0),
    "deepseek": (0.28, 0.42),
    "gemini": (1.25, 10.0),
}


@dataclass(frozen=True)
class Spend:
    """What a turn cost: exact for a local model, an estimate for a cloud one."""

    usd: float | None
    estimated: bool


def price_of(model_key: str) -> tuple[float, float] | None:
    """USD per million (input, output) tokens for a cloud model, or None when unknown."""
    try:
        provider, model = parse_key(model_key)
    except ValueError:
        return None
    for prefix, input_price, output_price in PRICES.get(provider.id, ()):
        if model.startswith(prefix):
            return input_price, output_price
    return DEFAULT_PRICES.get(provider.id)


def spend(model_key: str, input_tokens: int, output_tokens: int) -> Spend:
    """The money a request spent. Local models are free; an unknown cloud price is None."""
    if not is_cloud(model_key):
        return Spend(0.0, False)
    price = price_of(model_key)
    if price is None:
        return Spend(None, True)
    input_price, output_price = price
    usd = max(0, input_tokens) / 1_000_000 * input_price + max(0, output_tokens) / 1_000_000 * output_price
    return Spend(round(usd, 6), True)
