from __future__ import annotations

import math


def kelly_fraction(
    estimated_prob: float,
    market_price: float,
    fraction_multiplier: float = 0.25,
) -> float:
    """Calculate the optimal fraction of bankroll to bet using fractional Kelly.

    Args:
        estimated_prob: Your estimated probability of the outcome (0-1).
        market_price: Current market price / cost per share (0-1).
        fraction_multiplier: Kelly fraction (0.25 = quarter-Kelly, very conservative).

    Returns:
        Fraction of bankroll to bet (0-1). Returns 0 if no edge.
    """
    if market_price <= 0 or market_price >= 1:
        return 0.0
    if estimated_prob <= 0 or estimated_prob >= 1:
        return 0.0

    # Net odds: if you pay `market_price`, you win `1 - market_price` in profit
    b = (1 - market_price) / market_price
    p = estimated_prob
    q = 1 - p

    # Kelly formula: f = (p*b - q) / b
    f = (p * b - q) / b

    if f <= 0:
        return 0.0

    return min(f * fraction_multiplier, 1.0)


def calculate_position_size(
    bankroll: float,
    estimated_prob: float,
    market_price: float,
    kelly_mult: float = 0.25,
    max_position_pct: float = 0.10,
) -> float:
    """Calculate the dollar amount to bet.

    Args:
        bankroll: Total available capital in USDC.
        estimated_prob: Your estimated probability (0-1).
        market_price: Current share price (0-1).
        kelly_mult: Kelly fraction multiplier.
        max_position_pct: Maximum fraction of bankroll for any single position.

    Returns:
        Dollar amount to bet in USDC.
    """
    if bankroll <= 0:
        return 0.0

    frac = kelly_fraction(estimated_prob, market_price, kelly_mult)
    if frac <= 0:
        return 0.0

    size = bankroll * frac
    max_size = bankroll * max_position_pct
    size = min(size, max_size)

    # Round down to 2 decimals (USDC precision)
    return math.floor(size * 100) / 100
