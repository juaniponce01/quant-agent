from __future__ import annotations

import logging
from datetime import datetime

logger = logging.getLogger(__name__)


class DrawdownTracker:
    """Tracks portfolio drawdown from peak equity."""

    def __init__(self):
        self.peak: float = 0.0
        self.current: float = 0.0
        self.max_drawdown_seen: float = 0.0
        self.history: list[tuple[datetime, float, float]] = []  # (time, equity, drawdown)

    def update(self, equity: float) -> float:
        """Update with current equity. Returns current drawdown as fraction."""
        self.current = equity
        if equity > self.peak:
            self.peak = equity

        drawdown = 0.0
        if self.peak > 0:
            drawdown = (self.peak - equity) / self.peak

        if drawdown > self.max_drawdown_seen:
            self.max_drawdown_seen = drawdown

        self.history.append((datetime.utcnow(), equity, drawdown))
        # Keep last 1000 entries
        if len(self.history) > 1000:
            self.history = self.history[-1000:]

        return drawdown

    def get_stats(self) -> dict:
        return {
            "peak_equity": self.peak,
            "current_equity": self.current,
            "current_drawdown": (self.peak - self.current) / self.peak if self.peak > 0 else 0,
            "max_drawdown_seen": self.max_drawdown_seen,
        }
