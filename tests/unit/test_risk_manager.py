import pytest
from datetime import datetime, timezone, timedelta

from quant_agent.config import RiskConfig
from quant_agent.core.enums import Platform, Side
from quant_agent.core.models import Market, Outcome, Position, Signal
from quant_agent.risk.manager import RiskManager


@pytest.fixture
def risk_config():
    return RiskConfig(
        max_drawdown_pct=0.30,
        kelly_fraction=0.25,
        max_position_pct=0.10,
        min_balance_usdc=5.0,
        max_open_positions=3,
        max_daily_trades=5,
        cooldown_after_loss_secs=0,
    )


@pytest.fixture
def risk_manager(risk_config):
    rm = RiskManager(risk_config)
    rm.update_balance(100.0)  # Set initial balance
    return rm


@pytest.fixture
def sample_signal():
    market = Market(
        market_id="test-market",
        platform=Platform.POLYMARKET,
        title="Test market",
        outcomes=(
            Outcome(outcome_id="yes", label="Yes", price=0.96, token_id="tok-yes"),
        ),
        volume_24h=10000,
        liquidity=5000,
        end_date=datetime.now(timezone.utc) + timedelta(days=3),
        url="https://polymarket.com/test",
    )
    return Signal(
        strategy_name="near_resolution",
        market=market,
        outcome=market.outcomes[0],
        side=Side.BUY,
        confidence=0.99,
        target_price=0.96,
        raw_edge=0.04,
    )


class TestRiskManager:
    def test_approves_good_signal(self, risk_manager, sample_signal):
        order = risk_manager.check_pre_trade(sample_signal, 100.0, [])
        assert order is not None
        assert order.size_usdc > 0
        assert order.limit_price == 0.96

    def test_rejects_when_dead_switch_triggered(self, risk_manager, sample_signal):
        risk_manager.dead_switch.is_triggered = True
        order = risk_manager.check_pre_trade(sample_signal, 100.0, [])
        assert order is None

    def test_rejects_duplicate_position(self, risk_manager, sample_signal):
        existing = Position(
            position_id="test-market:yes",
            platform=Platform.POLYMARKET,
            market_id="test-market",
            market_title="Test",
            outcome_id="yes",
            outcome_label="Yes",
            side=Side.BUY,
            shares=10,
            avg_entry_price=0.95,
            current_price=0.96,
        )
        order = risk_manager.check_pre_trade(sample_signal, 100.0, [existing])
        assert order is None

    def test_rejects_at_max_positions(self, risk_manager, sample_signal):
        positions = [
            Position(
                position_id=f"market-{i}:out",
                platform=Platform.POLYMARKET,
                market_id=f"market-{i}",
                market_title="Test",
                outcome_id="out",
                outcome_label="Yes",
                side=Side.BUY,
                shares=5,
                avg_entry_price=0.95,
                current_price=0.96,
            )
            for i in range(3)
        ]
        order = risk_manager.check_pre_trade(sample_signal, 100.0, positions)
        assert order is None

    def test_rejects_at_daily_limit(self, risk_manager, sample_signal):
        for _ in range(5):
            risk_manager.record_trade()
        order = risk_manager.check_pre_trade(sample_signal, 100.0, [])
        assert order is None

    def test_position_size_capped(self, risk_manager, sample_signal):
        order = risk_manager.check_pre_trade(sample_signal, 100.0, [])
        assert order is not None
        assert order.size_usdc <= 10.0  # max 10% of 100

    def test_rejects_low_balance(self, risk_manager, sample_signal):
        order = risk_manager.check_pre_trade(sample_signal, 1.0, [])
        assert order is None  # Kelly size too small
