from __future__ import annotations

import logging

from quant_agent.config import RiskConfig
from quant_agent.core.models import OrderRequest, Position, Signal
from quant_agent.risk.dead_switch import DeadSwitch
from quant_agent.risk.kelly import calculate_position_size
from quant_agent.risk.limits import PositionLimits

logger = logging.getLogger(__name__)


class RiskManager:
    """Central risk gate. Every signal must pass through here before execution."""

    def __init__(self, config: RiskConfig):
        self.config = config
        self.dead_switch = DeadSwitch(
            min_balance=config.min_balance_usdc,
            max_drawdown_pct=config.max_drawdown_pct,
        )
        self.limits = PositionLimits(
            max_open_positions=config.max_open_positions,
            max_position_pct=config.max_position_pct,
            max_daily_trades=config.max_daily_trades,
            cooldown_after_loss_secs=config.cooldown_after_loss_secs,
        )

    def check_pre_trade(
        self,
        signal: Signal,
        balance: float,
        open_positions: list[Position],
    ) -> OrderRequest | None:
        """Run all pre-trade risk checks. Returns an OrderRequest if approved, None if rejected."""
        # Dead switch check
        if self.dead_switch.is_triggered:
            logger.warning("Trade rejected: dead man's switch is triggered")
            return None

        # Calculate position size using Kelly
        size_usdc = calculate_position_size(
            bankroll=balance,
            estimated_prob=signal.confidence,
            market_price=signal.target_price,
            kelly_mult=self.config.kelly_fraction,
            max_position_pct=self.config.max_position_pct,
        )

        if size_usdc < 1.0:
            logger.debug(
                f"Signal rejected: kelly size too small (${size_usdc:.2f}) "
                f"for {signal.strategy_name}"
            )
            return None

        # Check limits
        can_trade, reason = self.limits.check_can_trade(
            open_positions=open_positions,
            balance=balance,
            proposed_size_usdc=size_usdc,
            market_id=signal.market.market_id,
        )
        if not can_trade:
            logger.info(f"Trade rejected: {reason}")
            return None

        # Calculate shares
        if signal.target_price <= 0:
            return None
        shares = size_usdc / signal.target_price

        logger.info(
            f"Trade approved: {signal.strategy_name} | "
            f"${size_usdc:.2f} ({shares:.2f} shares @ {signal.target_price:.4f}) | "
            f"edge={signal.raw_edge:.2%} confidence={signal.confidence:.2%}"
        )

        return OrderRequest(
            signal=signal,
            size_usdc=size_usdc,
            size_shares=shares,
            limit_price=signal.target_price,
        )

    def update_balance(self, balance: float) -> bool:
        """Update dead switch with current balance. Returns True if newly triggered."""
        return self.dead_switch.update(balance)

    def record_trade(self) -> None:
        self.limits.record_trade()

    def record_loss(self) -> None:
        self.limits.record_loss()

    def reset_daily(self) -> None:
        self.limits.reset_daily()
