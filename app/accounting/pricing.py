"""Integer micro-dollar pricing. V1 used float USD (0.1 + 0.2 != 0.3)."""
from __future__ import annotations

from app.config import settings


def price_per_1k(model: str) -> int:
    return settings.small_price_micros_per_1k if model == "small" else settings.large_price_micros_per_1k


def cost_micros(model: str, prompt_tokens: int, completion_tokens: int) -> int:
    """Ceil so that rounding never under-reserves relative to the settled charge."""
    total = prompt_tokens + completion_tokens
    return -(-total * price_per_1k(model) // 1000)


def max_cost_micros(model: str, prompt_tokens: int, max_output_tokens: int) -> int:
    """Upper bound used for reservation: output can never exceed max_output_tokens
    (enforced by validation and by the backend's max_new_tokens)."""
    return max(1, cost_micros(model, prompt_tokens, max_output_tokens))
