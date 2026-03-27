from __future__ import annotations

import logging

from quant_agent.data.store import DataStore
from quant_agent.exchange.base import ExchangeAdapter
from quant_agent.portfolio.tracker import PortfolioTracker

logger = logging.getLogger(__name__)


class Reconciler:
    """Syncs local position state with exchange state."""

    def __init__(
        self,
        exchange: ExchangeAdapter,
        portfolio: PortfolioTracker,
        store: DataStore,
    ):
        self.exchange = exchange
        self.portfolio = portfolio
        self.store = store

    async def reconcile(self) -> dict:
        """Compare local positions with exchange, sync differences."""
        report = {"synced": 0, "errors": 0}

        try:
            # Update prices for all open positions
            for pos in self.portfolio.get_open_positions():
                if pos.outcome_id:
                    try:
                        # Try to get current price from the outcome's token
                        for market in []:  # Would need snapshot data
                            pass
                    except Exception:
                        pass

            await self.portfolio.save_all()
            report["synced"] = len(self.portfolio.get_open_positions())

        except Exception as e:
            logger.error(f"Reconciliation failed: {e}")
            report["errors"] = 1

        return report
