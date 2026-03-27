from __future__ import annotations

from abc import ABC, abstractmethod

from quant_agent.core.models import Signal
from quant_agent.data.snapshot import MarketDataSnapshot


class Strategy(ABC):
    """Abstract base for all trading strategies."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique strategy name."""

    @abstractmethod
    async def evaluate(self, snapshot: MarketDataSnapshot) -> list[Signal]:
        """Analyze market data and return trading signals.

        Strategies must be pure functions of the snapshot data.
        They must never call exchange APIs directly.
        """
