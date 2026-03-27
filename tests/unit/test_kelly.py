import pytest

from quant_agent.risk.kelly import calculate_position_size, kelly_fraction


class TestKellyFraction:
    def test_positive_edge(self):
        # Buy at 0.50 when you think probability is 0.60
        frac = kelly_fraction(0.60, 0.50, fraction_multiplier=1.0)
        assert frac > 0
        assert frac == pytest.approx(0.20, abs=0.01)

    def test_no_edge(self):
        # Price matches your estimate -> no edge -> 0
        frac = kelly_fraction(0.50, 0.50, fraction_multiplier=1.0)
        assert frac == 0.0

    def test_negative_edge(self):
        # Buy at 0.70 when you think probability is 0.50
        frac = kelly_fraction(0.50, 0.70, fraction_multiplier=1.0)
        assert frac == 0.0

    def test_quarter_kelly(self):
        full = kelly_fraction(0.60, 0.50, fraction_multiplier=1.0)
        quarter = kelly_fraction(0.60, 0.50, fraction_multiplier=0.25)
        assert quarter == pytest.approx(full * 0.25, abs=0.001)

    def test_extreme_high_prob(self):
        # Near-certain outcome
        frac = kelly_fraction(0.99, 0.96, fraction_multiplier=0.25)
        assert frac > 0

    def test_invalid_price_zero(self):
        assert kelly_fraction(0.5, 0.0) == 0.0

    def test_invalid_price_one(self):
        assert kelly_fraction(0.5, 1.0) == 0.0

    def test_invalid_prob_zero(self):
        assert kelly_fraction(0.0, 0.5) == 0.0

    def test_capped_at_one(self):
        # Even with huge edge, fraction can't exceed 1.0
        frac = kelly_fraction(0.99, 0.01, fraction_multiplier=10.0)
        assert frac <= 1.0


class TestCalculatePositionSize:
    def test_basic_sizing(self):
        size = calculate_position_size(
            bankroll=1000,
            estimated_prob=0.97,
            market_price=0.95,
            kelly_mult=0.25,
            max_position_pct=0.10,
        )
        assert 0 < size <= 100  # Max 10% of 1000

    def test_zero_bankroll(self):
        size = calculate_position_size(
            bankroll=0, estimated_prob=0.97, market_price=0.95
        )
        assert size == 0.0

    def test_no_edge(self):
        size = calculate_position_size(
            bankroll=1000, estimated_prob=0.50, market_price=0.50
        )
        assert size == 0.0

    def test_max_position_cap(self):
        size = calculate_position_size(
            bankroll=1000,
            estimated_prob=0.99,
            market_price=0.50,
            kelly_mult=1.0,
            max_position_pct=0.05,
        )
        assert size <= 50  # 5% of 1000

    def test_small_bankroll(self):
        size = calculate_position_size(
            bankroll=10,
            estimated_prob=0.97,
            market_price=0.96,
            kelly_mult=0.25,
            max_position_pct=0.10,
        )
        # With $10 bankroll, should be very small or 0
        assert size >= 0
        assert size <= 1.0
