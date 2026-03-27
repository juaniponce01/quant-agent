from __future__ import annotations

import logging

from quant_agent.config import StrategyConfig
from quant_agent.core.models import Signal
from quant_agent.data.snapshot import MarketDataSnapshot
from quant_agent.strategy.base import Strategy
from quant_agent.strategy.registry import get_strategy_class

logger = logging.getLogger(__name__)


class StrategyEngine:
    """Loads, runs, and ranks all enabled strategies."""

    def __init__(self, config: StrategyConfig):
        self.config = config
        self.strategies: list[Strategy] = []

    def load_strategies(self) -> None:
        # Force import to trigger registrations
        import quant_agent.strategy.near_resolution  # noqa: F401

        try:
            import quant_agent.strategy.arbitrage.intra_platform  # noqa: F401
        except ImportError:
            pass

        for name in self.config.enabled_strategies:
            cls = get_strategy_class(name)
            if cls is None:
                logger.warning(f"Strategy '{name}' not found in registry, skipping")
                continue
            strategy = cls(self.config)
            self.strategies.append(strategy)
            logger.info(f"Loaded strategy: {name}")

        if not self.strategies:
            logger.warning("No strategies loaded!")

    async def evaluate_all(self, snapshot: MarketDataSnapshot) -> list[Signal]:
        """Run all strategies and return signals sorted by edge * confidence."""
        all_signals: list[Signal] = []

        for strategy in self.strategies:
            try:
                signals = await strategy.evaluate(snapshot)
                all_signals.extend(signals)
                if signals:
                    logger.info(f"{strategy.name}: generated {len(signals)} signals")
            except Exception as e:
                logger.error(f"Strategy {strategy.name} failed: {e}", exc_info=True)

        # Sort by edge * confidence (best opportunities first)
        all_signals.sort(key=lambda s: s.raw_edge * s.confidence, reverse=True)

        return all_signals
