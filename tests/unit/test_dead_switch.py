import pytest

from quant_agent.risk.dead_switch import DeadSwitch


class TestDeadSwitch:
    def test_initial_state(self):
        ds = DeadSwitch(min_balance=5.0, max_drawdown_pct=0.30)
        assert not ds.is_triggered
        assert ds.peak_balance == 0.0

    def test_tracks_peak(self):
        ds = DeadSwitch(min_balance=5.0, max_drawdown_pct=0.30)
        ds.update(100.0)
        assert ds.peak_balance == 100.0
        ds.update(110.0)
        assert ds.peak_balance == 110.0
        ds.update(105.0)
        assert ds.peak_balance == 110.0  # Peak doesn't decrease

    def test_triggers_on_low_balance(self):
        ds = DeadSwitch(min_balance=10.0, max_drawdown_pct=0.30)
        ds.update(100.0)
        assert not ds.is_triggered

        triggered = ds.update(9.0)
        assert triggered is True
        assert ds.is_triggered
        assert "below minimum" in ds.trigger_reason

    def test_triggers_on_drawdown(self):
        ds = DeadSwitch(min_balance=5.0, max_drawdown_pct=0.30)
        ds.update(100.0)
        assert not ds.is_triggered

        # 35% drawdown (> 30% threshold)
        triggered = ds.update(65.0)
        assert triggered is True
        assert ds.is_triggered
        assert "Drawdown" in ds.trigger_reason

    def test_no_double_trigger(self):
        ds = DeadSwitch(min_balance=10.0, max_drawdown_pct=0.30)
        ds.update(100.0)

        # First trigger
        triggered = ds.update(5.0)
        assert triggered is True

        # Second update shouldn't return True again
        triggered = ds.update(3.0)
        assert triggered is False
        assert ds.is_triggered  # Still triggered

    def test_drawdown_just_below_threshold(self):
        ds = DeadSwitch(min_balance=5.0, max_drawdown_pct=0.30)
        ds.update(100.0)

        # 25% drawdown (below 30% threshold)
        triggered = ds.update(75.0)
        assert triggered is False
        assert not ds.is_triggered

    def test_drawdown_exact_threshold(self):
        ds = DeadSwitch(min_balance=5.0, max_drawdown_pct=0.30)
        ds.update(100.0)

        # Exactly 30% drawdown
        triggered = ds.update(70.0)
        assert triggered is True

    def test_get_status(self):
        ds = DeadSwitch(min_balance=5.0, max_drawdown_pct=0.30)
        ds.update(100.0)
        ds.update(90.0)

        status = ds.get_status()
        assert status["triggered"] is False
        assert status["peak_balance"] == 100.0
        assert status["current_balance"] == 90.0
        assert status["drawdown_pct"] == pytest.approx(0.10)

    def test_zero_balance_triggers(self):
        ds = DeadSwitch(min_balance=5.0, max_drawdown_pct=0.30)
        ds.update(100.0)
        triggered = ds.update(0.0)
        assert triggered is True
