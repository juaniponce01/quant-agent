from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime

from quant_agent.core.enums import OrderStatus, Side
from quant_agent.core.models import OrderRequest, Trade
from quant_agent.data.store import DataStore
from quant_agent.exchange.base import ExchangeAdapter

logger = logging.getLogger(__name__)


@dataclass
class ExecutionResult:
    success: bool
    trade: Trade | None = None
    error: str = ""


class ExecutionEngine:
    """Executes approved orders against the exchange."""

    def __init__(self, exchange: ExchangeAdapter, store: DataStore):
        self.exchange = exchange
        self.store = store

    async def execute(self, order: OrderRequest) -> ExecutionResult:
        """Execute an order request. Returns the result."""
        signal = order.signal

        # Pre-execution price check: verify the price hasn't moved too much
        try:
            if signal.outcome.token_id:
                current_price = await self.exchange.fetch_price(signal.outcome.token_id)
                price_diff = abs(current_price - order.limit_price) / order.limit_price
                if price_diff > 0.01:  # 1% price movement threshold
                    return ExecutionResult(
                        success=False,
                        error=(
                            f"Price moved {price_diff:.2%}: "
                            f"expected={order.limit_price:.4f}, "
                            f"current={current_price:.4f}"
                        ),
                    )
        except Exception as e:
            logger.warning(f"Pre-execution price check failed: {e}")

        # Place the order
        token_id = signal.outcome.token_id
        if not token_id:
            return ExecutionResult(success=False, error="No token_id for outcome")

        try:
            order_id = await self.exchange.place_limit_order(
                token_id=token_id,
                side=signal.side,
                price=order.limit_price,
                size=order.size_shares,
            )
        except Exception as e:
            logger.error(f"Order placement failed: {e}")
            return ExecutionResult(success=False, error=str(e))

        # Record the trade
        trade = Trade(
            trade_id=str(uuid.uuid4()),
            order_id=str(order_id),
            strategy=signal.strategy_name,
            platform=signal.market.platform,
            market_id=signal.market.market_id,
            market_title=signal.market.title,
            outcome_id=signal.outcome.outcome_id,
            outcome_label=signal.outcome.label,
            side=signal.side,
            price=order.limit_price,
            size_usdc=order.size_usdc,
            shares=order.size_shares,
            fee_usdc=0.0,
            status=OrderStatus.FILLED,
            created_at=datetime.utcnow(),
            filled_at=datetime.utcnow(),
        )

        try:
            await self.store.save_trade(trade)
        except Exception as e:
            logger.error(f"Failed to save trade: {e}")

        logger.info(
            f"EXECUTED: {signal.side.value.upper()} {order.size_shares:.2f} shares "
            f"@ ${order.limit_price:.4f} | {signal.market.title[:50]} | "
            f"${order.size_usdc:.2f}"
        )

        return ExecutionResult(success=True, trade=trade)
