from __future__ import annotations

from quant_agent.config import AppConfig
from quant_agent.exchange.base import ExchangeAdapter
from quant_agent.exchange.paper import PaperTradingAdapter
from quant_agent.exchange.polymarket import PolymarketAdapter


def create_exchange(config: AppConfig) -> ExchangeAdapter:
    """Create the appropriate exchange adapter based on config."""
    polymarket = PolymarketAdapter(config.exchange)

    if config.paper_trading:
        return PaperTradingAdapter(polymarket, initial_balance=100.0)

    return polymarket
