import pytest
from datetime import datetime, timezone, timedelta

from quant_agent.config import StrategyConfig
from quant_agent.core.enums import Platform, Side
from quant_agent.core.models import Market, Outcome
from quant_agent.data.snapshot import MarketDataSnapshot
from quant_agent.strategy.near_resolution import NearResolutionStrategy


@pytest.fixture
def strategy():
    config = StrategyConfig(
        near_resolution_min_prob=0.95,
        near_resolution_max_prob=0.99,
        near_resolution_max_days=7,
        near_resolution_min_volume=100.0,
    )
    return NearResolutionStrategy(config)


def make_market(
    price_yes: float = 0.96,
    days_until_end: float = 3,
    volume: float = 5000,
    market_id: str = "test",
) -> Market:
    end = datetime.now(timezone.utc) + timedelta(days=days_until_end)
    return Market(
        market_id=market_id,
        platform=Platform.POLYMARKET,
        title="Will X happen?",
        outcomes=(
            Outcome(outcome_id="yes", label="Yes", price=price_yes, token_id="tok-yes"),
            Outcome(outcome_id="no", label="No", price=1 - price_yes, token_id="tok-no"),
        ),
        volume_24h=volume,
        liquidity=volume / 2,
        end_date=end,
        url="https://polymarket.com/test",
    )


def make_snapshot(markets: list[Market]) -> MarketDataSnapshot:
    return MarketDataSnapshot(
        timestamp=datetime.now(timezone.utc),
        markets=tuple(markets),
        balance=100.0,
    )


class TestNearResolutionStrategy:
    @pytest.mark.asyncio
    async def test_finds_near_resolution_opportunity(self, strategy):
        snapshot = make_snapshot([make_market(price_yes=0.96, days_until_end=3)])
        signals = await strategy.evaluate(snapshot)
        assert len(signals) == 1
        assert signals[0].side == Side.BUY
        assert signals[0].raw_edge == pytest.approx(0.04)
        assert signals[0].target_price == 0.96

    @pytest.mark.asyncio
    async def test_skips_low_probability(self, strategy):
        # 0.50 is below min_prob of 0.95
        snapshot = make_snapshot([make_market(price_yes=0.50)])
        signals = await strategy.evaluate(snapshot)
        assert len(signals) == 0

    @pytest.mark.asyncio
    async def test_skips_too_high_probability(self, strategy):
        # 0.995 is above max_prob of 0.99
        snapshot = make_snapshot([make_market(price_yes=0.995)])
        signals = await strategy.evaluate(snapshot)
        assert len(signals) == 0

    @pytest.mark.asyncio
    async def test_skips_market_too_far_out(self, strategy):
        snapshot = make_snapshot([make_market(days_until_end=30)])
        signals = await strategy.evaluate(snapshot)
        assert len(signals) == 0

    @pytest.mark.asyncio
    async def test_skips_expired_market(self, strategy):
        snapshot = make_snapshot([make_market(days_until_end=-1)])
        signals = await strategy.evaluate(snapshot)
        assert len(signals) == 0

    @pytest.mark.asyncio
    async def test_skips_low_volume(self, strategy):
        snapshot = make_snapshot([make_market(volume=10)])
        signals = await strategy.evaluate(snapshot)
        assert len(signals) == 0

    @pytest.mark.asyncio
    async def test_skips_no_end_date(self, strategy):
        market = Market(
            market_id="no-end",
            platform=Platform.POLYMARKET,
            title="No end date",
            outcomes=(
                Outcome(outcome_id="yes", label="Yes", price=0.96, token_id="tok"),
            ),
            volume_24h=5000,
            liquidity=2500,
            end_date=None,
            url="https://polymarket.com/test",
        )
        snapshot = make_snapshot([market])
        signals = await strategy.evaluate(snapshot)
        assert len(signals) == 0

    @pytest.mark.asyncio
    async def test_multiple_markets(self, strategy):
        markets = [
            make_market(price_yes=0.96, market_id="m1"),
            make_market(price_yes=0.50, market_id="m2"),  # too low
            make_market(price_yes=0.98, market_id="m3"),
        ]
        snapshot = make_snapshot(markets)
        signals = await strategy.evaluate(snapshot)
        assert len(signals) == 2  # m1 and m3

    @pytest.mark.asyncio
    async def test_signal_metadata(self, strategy):
        snapshot = make_snapshot([make_market(price_yes=0.96, days_until_end=3)])
        signals = await strategy.evaluate(snapshot)
        assert "days_to_resolution" in signals[0].metadata
        assert "annualized_return" in signals[0].metadata
        assert signals[0].metadata["days_to_resolution"] == pytest.approx(3.0, abs=0.1)
