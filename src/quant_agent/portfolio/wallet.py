from __future__ import annotations

import logging

from quant_agent.data.store import DataStore
from quant_agent.exchange.base import ExchangeAdapter

logger = logging.getLogger(__name__)


class WalletManager:
    """Monitors the wallet balance on the exchange."""

    def __init__(self, exchange: ExchangeAdapter, store: DataStore):
        self.exchange = exchange
        self.store = store
        self.last_balance: float = 0.0

    async def get_balance(self) -> float:
        """Get current available USDC balance."""
        try:
            self.last_balance = await self.exchange.get_balance()
            return self.last_balance
        except Exception as e:
            logger.error(f"Failed to get balance: {e}")
            return self.last_balance

    async def snapshot_balance(self) -> None:
        """Save current balance to database for historical tracking."""
        balance = await self.get_balance()
        try:
            await self.store.save_balance_snapshot(
                available=balance,
                locked=0.0,  # TODO: calculate from open positions
                total=balance,
            )
        except Exception as e:
            logger.error(f"Failed to save balance snapshot: {e}")
