from __future__ import annotations

from abc import ABC, abstractmethod

from quant_agent.core.enums import Side
from quant_agent.core.models import Market, OrderBook, Position


class ExchangeAdapter(ABC):
    """Abstract interface for all exchange interactions."""

    @abstractmethod
    async def connect(self) -> None:
        """Initialize connection and authenticate."""

    @abstractmethod
    async def disconnect(self) -> None:
        """Clean shutdown."""

    @abstractmethod
    async def get_balance(self) -> float:
        """Return available USDC balance."""

    @abstractmethod
    async def fetch_markets(self, limit: int = 100) -> list[Market]:
        """Fetch active markets."""

    @abstractmethod
    async def fetch_order_book(self, token_id: str) -> OrderBook:
        """Fetch current order book for a token."""

    @abstractmethod
    async def fetch_price(self, token_id: str) -> float:
        """Fetch current midpoint price."""

    @abstractmethod
    async def place_limit_order(
        self, token_id: str, side: Side, price: float, size: float
    ) -> str:
        """Place a limit order. Returns order_id."""

    @abstractmethod
    async def place_market_order(
        self, token_id: str, side: Side, amount_usdc: float
    ) -> str:
        """Place a market order. Returns order_id."""

    @abstractmethod
    async def cancel_order(self, order_id: str) -> bool:
        """Cancel a single order."""

    @abstractmethod
    async def cancel_all_orders(self) -> int:
        """Cancel all open orders. Returns count cancelled."""

    @abstractmethod
    async def fetch_open_orders(self) -> list[dict]:
        """Fetch all open orders."""
