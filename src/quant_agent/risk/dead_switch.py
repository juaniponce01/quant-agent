from __future__ import annotations

import logging
from datetime import datetime

logger = logging.getLogger(__name__)


class DeadSwitch:
    """Dead man's switch: stops the bot when it runs out of money.

    Triggers when:
    - Balance falls below min_balance_usdc
    - Drawdown from peak exceeds max_drawdown_pct
    """

    def __init__(self, min_balance: float = 5.0, max_drawdown_pct: float = 0.30):
        self.min_balance = min_balance
        self.max_drawdown_pct = max_drawdown_pct
        self.peak_balance: float = 0.0
        self.current_balance: float = 0.0
        self.is_triggered: bool = False
        self.trigger_reason: str = ""
        self.triggered_at: datetime | None = None

    def update(self, balance: float) -> bool:
        """Update with current balance. Returns True if newly triggered."""
        self.current_balance = balance

        if self.is_triggered:
            return False

        # Track peak (only update peak if balance is higher)
        if balance > self.peak_balance:
            self.peak_balance = balance

        # Check minimum balance
        if balance < self.min_balance:
            self._trigger(
                f"Balance ${balance:.2f} below minimum ${self.min_balance:.2f}"
            )
            return True

        # Check drawdown from peak
        if self.peak_balance > 0:
            drawdown = (self.peak_balance - balance) / self.peak_balance
            if drawdown >= self.max_drawdown_pct:
                self._trigger(
                    f"Drawdown {drawdown:.1%} exceeds max {self.max_drawdown_pct:.1%} "
                    f"(peak=${self.peak_balance:.2f}, current=${balance:.2f})"
                )
                return True

        return False

    def _trigger(self, reason: str) -> None:
        self.is_triggered = True
        self.trigger_reason = reason
        self.triggered_at = datetime.utcnow()
        logger.critical(f"DEAD MAN'S SWITCH TRIGGERED: {reason}")

    def get_status(self) -> dict:
        drawdown = 0.0
        if self.peak_balance > 0:
            drawdown = (self.peak_balance - self.current_balance) / self.peak_balance

        return {
            "triggered": self.is_triggered,
            "trigger_reason": self.trigger_reason,
            "triggered_at": self.triggered_at,
            "current_balance": self.current_balance,
            "peak_balance": self.peak_balance,
            "drawdown_pct": drawdown,
            "min_balance": self.min_balance,
            "max_drawdown_pct": self.max_drawdown_pct,
        }
