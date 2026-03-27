from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime

from quant_agent.core.enums import Side
from quant_agent.core.models import Market, OrderBook, Position
from quant_agent.exchange.base import ExchangeAdapter

logger = logging.getLogger(__name__)


@dataclass
class PaperOrder:
    order_id: str
    token_id: str
    side: Side
    price: float
    size: float
    filled: bool = False
    created_at: datetime = field(default_factory=datetime.utcnow)


class PaperTradingAdapter(ExchangeAdapter):
    """Wraps a real exchange for market data, simulates order execution locally."""

    def __init__(self, real_adapter: ExchangeAdapter, initial_balance: float = 100.0):
        self._real = real_adapter
        self._balance = initial_balance
        self._orders: list[PaperOrder] = []
        self._positions: dict[str, float] = {}  # token_id -> shares
        self._next_id = 1

    async def connect(self) -> None:
        await self._real.connect()
        logger.info(f"Paper trading mode: initial balance ${self._balance:.2f}")

    async def disconnect(self) -> None:
        await self._real.disconnect()

    async def get_balance(self) -> float:
        return self._balance

    async def fetch_markets(self, limit: int = 100) -> list[Market]:
        return await self._real.fetch_markets(limit=limit)

    async def fetch_order_book(self, token_id: str) -> OrderBook:
        return await self._real.fetch_order_book(token_id)

    async def fetch_price(self, token_id: str) -> float:
        return await self._real.fetch_price(token_id)

    async def place_limit_order(
        self, token_id: str, side: Side, price: float, size: float
    ) -> str:
        order_id = f"paper-{self._next_id}"
        self._next_id += 1

        current_price = await self._real.fetch_price(token_id)

        if side == Side.BUY:
            cost = price * size
            if self._balance < cost:
                logger.warning(f"Paper: insufficient balance for {cost:.2f}")
                return order_id

            # Simulate fill if market price is at or below our limit
            if current_price <= price:
                self._balance -= cost
                self._positions[token_id] = self._positions.get(token_id, 0) + size
                logger.info(
                    f"Paper FILL: BUY {size:.2f}@{price:.4f} ({token_id[:12]}...) "
                    f"balance=${self._balance:.2f}"
                )
                self._orders.append(
                    PaperOrder(order_id, token_id, side, price, size, filled=True)
                )
            else:
                self._orders.append(
                    PaperOrder(order_id, token_id, side, price, size, filled=False)
                )
        else:
            held = self._positions.get(token_id, 0)
            sell_size = min(size, held)
            if sell_size > 0:
                self._balance += price * sell_size
                self._positions[token_id] = held - sell_size
                logger.info(
                    f"Paper FILL: SELL {sell_size:.2f}@{price:.4f} ({token_id[:12]}...) "
                    f"balance=${self._balance:.2f}"
                )
                self._orders.append(
                    PaperOrder(order_id, token_id, side, price, sell_size, filled=True)
                )

        return order_id

    async def place_market_order(
        self, token_id: str, side: Side, amount_usdc: float
    ) -> str:
        current_price = await self._real.fetch_price(token_id)
        if current_price <= 0:
            return f"paper-fail-{self._next_id}"

        size = amount_usdc / current_price
        return await self.place_limit_order(token_id, side, current_price, size)

    async def cancel_order(self, order_id: str) -> bool:
        for order in self._orders:
            if order.order_id == order_id and not order.filled:
                self._orders.remove(order)
                return True
        return False

    async def cancel_all_orders(self) -> int:
        unfilled = [o for o in self._orders if not o.filled]
        self._orders = [o for o in self._orders if o.filled]
        return len(unfilled)

    async def fetch_open_orders(self) -> list[dict]:
        return [
            {
                "order_id": o.order_id,
                "token_id": o.token_id,
                "side": o.side.value,
                "price": o.price,
                "size": o.size,
            }
            for o in self._orders
            if not o.filled
        ]
