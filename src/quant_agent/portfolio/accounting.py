from __future__ import annotations

from quant_agent.core.enums import Side
from quant_agent.core.models import Position


def calculate_unrealized_pnl(position: Position) -> float:
    """Calculate unrealized P&L for a position."""
    if position.side == Side.BUY:
        return (position.current_price - position.avg_entry_price) * position.shares
    return (position.avg_entry_price - position.current_price) * position.shares


def calculate_realized_pnl(
    entry_price: float, exit_price: float, shares: float, side: Side
) -> float:
    """Calculate realized P&L for a closed trade."""
    if side == Side.BUY:
        return (exit_price - entry_price) * shares
    return (entry_price - exit_price) * shares
