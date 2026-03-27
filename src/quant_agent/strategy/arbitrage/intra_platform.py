from __future__ import annotations

import logging

from quant_agent.config import StrategyConfig
from quant_agent.core.enums import Side
from quant_agent.core.models import Signal
from quant_agent.data.snapshot import MarketDataSnapshot
from quant_agent.strategy.base import Strategy
from quant_agent.strategy.registry import register_strategy

logger = logging.getLogger(__name__)


@register_strategy
class IntraPlatformArbitrageStrategy(Strategy):
    """Detect markets where outcome probabilities don't sum to 100%.

    In a binary market, YES + NO should equal 1.00. When the sum is
    significantly less than 1.00, buying both sides locks in a profit
    at resolution. When the sum is significantly more than 1.00, there
    may be a mispricing to exploit on the cheaper side.

    For multi-outcome markets (neg-risk), all outcomes should sum to 1.00.
    """

    def __init__(self, config: StrategyConfig):
        self.min_spread = config.arbitrage_min_spread

    @property
    def name(self) -> str:
        return "intra_platform_arbitrage"

    async def evaluate(self, snapshot: MarketDataSnapshot) -> list[Signal]:
        signals: list[Signal] = []

        for market in snapshot.markets:
            if len(market.outcomes) < 2:
                continue

            price_sum = sum(o.price for o in market.outcomes)

            # Case 1: Sum < 1.0 - buy all outcomes for guaranteed profit
            if price_sum < (1.0 - self.min_spread):
                edge = 1.0 - price_sum
                # Buy the cheapest outcome (highest potential return)
                cheapest = min(market.outcomes, key=lambda o: o.price)

                if cheapest.price > 0 and cheapest.token_id:
                    signals.append(
                        Signal(
                            strategy_name=self.name,
                            market=market,
                            outcome=cheapest,
                            side=Side.BUY,
                            confidence=min(0.99, 1.0 - cheapest.price),
                            target_price=cheapest.price,
                            raw_edge=edge,
                            metadata={
                                "price_sum": round(price_sum, 4),
                                "type": "underpriced_sum",
                            },
                        )
                    )

            # Case 2: Binary market where one side is clearly mispriced
            if len(market.outcomes) == 2:
                yes_price = market.outcomes[0].price
                no_price = market.outcomes[1].price

                # If YES + NO > 1.0 + min_spread, one side is overpriced
                if price_sum > (1.0 + self.min_spread):
                    # Buy the cheaper side (less overpriced)
                    cheaper = min(market.outcomes, key=lambda o: o.price)
                    if cheaper.price > 0 and cheaper.token_id:
                        edge = price_sum - 1.0
                        signals.append(
                            Signal(
                                strategy_name=self.name,
                                market=market,
                                outcome=cheaper,
                                side=Side.BUY,
                                confidence=min(0.95, cheaper.price + edge / 2),
                                target_price=cheaper.price,
                                raw_edge=edge / 2,
                                metadata={
                                    "price_sum": round(price_sum, 4),
                                    "type": "overpriced_sum",
                                },
                            )
                        )

        if signals:
            logger.info(
                f"IntraPlatformArbitrage: found {len(signals)} opportunities"
            )

        return signals
