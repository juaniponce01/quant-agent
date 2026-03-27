from __future__ import annotations

import logging
from datetime import datetime

from quant_agent.core.enums import Side
from quant_agent.core.models import Position, Trade
from quant_agent.data.store import DataStore

logger = logging.getLogger(__name__)


class PortfolioTracker:
    """Tracks open positions and P&L."""

    def __init__(self, store: DataStore):
        self.store = store
        self.positions: dict[str, Position] = {}  # position_id -> Position
        self.total_realized_pnl: float = 0.0

    async def initialize(self) -> None:
        """Load open positions from the database."""
        positions = await self.store.get_open_positions()
        for p in positions:
            self.positions[p.position_id] = p
        logger.info(f"Loaded {len(self.positions)} open positions")

    def add_trade(self, trade: Trade) -> Position:
        """Create or update a position from a new trade."""
        # Use market_id + outcome_id as position key
        pos_id = f"{trade.market_id}:{trade.outcome_id}"

        if pos_id in self.positions and self.positions[pos_id].is_open:
            pos = self.positions[pos_id]
            # Average in
            total_cost = pos.avg_entry_price * pos.shares + trade.price * trade.shares
            total_shares = pos.shares + trade.shares
            pos.avg_entry_price = total_cost / total_shares if total_shares > 0 else 0
            pos.shares = total_shares
        else:
            pos = Position(
                position_id=pos_id,
                platform=trade.platform,
                market_id=trade.market_id,
                market_title=trade.market_title,
                outcome_id=trade.outcome_id,
                outcome_label=trade.outcome_label,
                side=trade.side,
                shares=trade.shares,
                avg_entry_price=trade.price,
                current_price=trade.price,
                opened_at=datetime.utcnow(),
            )
            self.positions[pos_id] = pos

        return pos

    def close_position(self, position_id: str, close_price: float) -> float:
        """Close a position and return realized P&L."""
        if position_id not in self.positions:
            return 0.0

        pos = self.positions[position_id]
        if pos.side == Side.BUY:
            pnl = (close_price - pos.avg_entry_price) * pos.shares
        else:
            pnl = (pos.avg_entry_price - close_price) * pos.shares

        pos.realized_pnl = pnl
        pos.is_open = False
        pos.closed_at = datetime.utcnow()
        self.total_realized_pnl += pnl

        return pnl

    def get_open_positions(self) -> list[Position]:
        return [p for p in self.positions.values() if p.is_open]

    def get_portfolio_summary(self) -> dict:
        open_positions = self.get_open_positions()
        total_unrealized = sum(p.unrealized_pnl for p in open_positions)
        total_locked = sum(p.avg_entry_price * p.shares for p in open_positions)

        return {
            "open_positions": len(open_positions),
            "total_locked_usdc": total_locked,
            "unrealized_pnl": total_unrealized,
            "realized_pnl": self.total_realized_pnl,
            "total_pnl": total_unrealized + self.total_realized_pnl,
        }

    async def save_all(self) -> None:
        """Persist all positions to the database."""
        for pos in self.positions.values():
            try:
                await self.store.save_position(pos)
            except Exception as e:
                logger.error(f"Failed to save position {pos.position_id}: {e}")
