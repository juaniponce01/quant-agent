from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from quant_agent.config import StrategyConfig
from quant_agent.core.enums import Side
from quant_agent.core.models import Signal
from quant_agent.data.snapshot import MarketDataSnapshot
from quant_agent.strategy.base import Strategy
from quant_agent.strategy.registry import register_strategy

logger = logging.getLogger(__name__)


@register_strategy
class NearResolutionStrategy(Strategy):
    """Buy near-certain outcomes close to market resolution.

    Logic: Find markets resolving within N days where one outcome is priced
    between min_prob and max_prob (e.g., 0.95-0.99). The edge is the difference
    between the near-certain probability and $1.00 (the payout at resolution).

    This is the safest strategy: outcomes at 0.95+ are near-certain, and
    the short time to resolution limits exposure to unexpected events.
    """

    def __init__(self, config: StrategyConfig):
        self.min_prob = config.near_resolution_min_prob
        self.max_prob = config.near_resolution_max_prob
        self.max_days = config.near_resolution_max_days
        self.min_volume = config.near_resolution_min_volume

    @property
    def name(self) -> str:
        return "near_resolution"

    async def evaluate(self, snapshot: MarketDataSnapshot) -> list[Signal]:
        signals: list[Signal] = []
        now = datetime.now(timezone.utc)
        max_end = now + timedelta(days=self.max_days)

        for market in snapshot.markets:
            # Must have an end date within our window
            if market.end_date is None:
                continue

            end_date = market.end_date
            if end_date.tzinfo is None:
                end_date = end_date.replace(tzinfo=timezone.utc)

            if end_date > max_end or end_date < now:
                continue

            # Minimum volume filter
            if market.volume_24h < self.min_volume:
                continue

            for outcome in market.outcomes:
                price = outcome.price

                # We want high-probability outcomes (near-certain winners)
                if not (self.min_prob <= price <= self.max_prob):
                    continue

                # Edge: buying at 0.96 means 0.04 profit when it resolves to 1.00
                edge = 1.0 - price

                # Confidence: higher price = more confidence in the outcome
                confidence = price

                # Days to resolution affects annualized return
                days_to_resolution = (end_date - now).total_seconds() / 86400
                if days_to_resolution < 0.1:
                    days_to_resolution = 0.1

                signals.append(
                    Signal(
                        strategy_name=self.name,
                        market=market,
                        outcome=outcome,
                        side=Side.BUY,
                        confidence=confidence,
                        target_price=price,
                        raw_edge=edge,
                        metadata={
                            "days_to_resolution": round(days_to_resolution, 2),
                            "annualized_return": round(
                                (edge / price) * (365 / days_to_resolution), 4
                            ),
                        },
                    )
                )

        if signals:
            logger.info(
                f"NearResolution: found {len(signals)} opportunities "
                f"(best edge: {signals[0].raw_edge:.2%})"
            )

        return signals
