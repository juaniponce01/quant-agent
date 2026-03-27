from __future__ import annotations

import logging
from datetime import datetime

from quant_agent.core.models import Position

logger = logging.getLogger(__name__)


class PositionLimits:
    """Enforces position limits and concentration checks."""

    def __init__(
        self,
        max_open_positions: int = 20,
        max_position_pct: float = 0.10,
        max_daily_trades: int = 50,
        cooldown_after_loss_secs: int = 300,
    ):
        self.max_open_positions = max_open_positions
        self.max_position_pct = max_position_pct
        self.max_daily_trades = max_daily_trades
        self.cooldown_secs = cooldown_after_loss_secs
        self.daily_trade_count: int = 0
        self.last_loss_time: datetime | None = None

    def check_can_trade(
        self,
        open_positions: list[Position],
        balance: float,
        proposed_size_usdc: float,
        market_id: str,
    ) -> tuple[bool, str]:
        """Check all limits. Returns (allowed, reason)."""
        # Daily trade limit
        if self.daily_trade_count >= self.max_daily_trades:
            return False, f"Daily trade limit reached ({self.max_daily_trades})"

        # Open positions limit
        if len(open_positions) >= self.max_open_positions:
            return False, f"Max open positions reached ({self.max_open_positions})"

        # Position concentration check
        if balance > 0 and proposed_size_usdc > balance * self.max_position_pct:
            max_allowed = balance * self.max_position_pct
            return False, (
                f"Position size ${proposed_size_usdc:.2f} exceeds "
                f"max {self.max_position_pct:.0%} of balance (${max_allowed:.2f})"
            )

        # Duplicate position check
        existing = [p for p in open_positions if p.market_id == market_id]
        if existing:
            return False, f"Already have an open position in market {market_id}"

        # Loss cooldown
        if self.last_loss_time and self.cooldown_secs > 0:
            elapsed = (datetime.utcnow() - self.last_loss_time).total_seconds()
            if elapsed < self.cooldown_secs:
                remaining = self.cooldown_secs - elapsed
                return False, f"Loss cooldown active: {remaining:.0f}s remaining"

        return True, ""

    def record_trade(self) -> None:
        self.daily_trade_count += 1

    def record_loss(self) -> None:
        self.last_loss_time = datetime.utcnow()

    def reset_daily(self) -> None:
        self.daily_trade_count = 0
        logger.info("Daily trade counter reset")
