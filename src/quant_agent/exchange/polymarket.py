from __future__ import annotations

import asyncio
import logging
from datetime import datetime

from py_clob_client.client import ClobClient
from py_clob_client.clob_types import (
    BalanceAllowanceParams,
    MarketOrderArgs,
    OrderArgs,
    OrderType,
)
from py_clob_client.constants import AMOY as CHAIN_ID_LOOKUP  # noqa: F401
from py_clob_client.order_builder.constants import BUY, SELL

from quant_agent.config import ExchangeConfig
from quant_agent.core.enums import Platform, Side
from quant_agent.core.models import Market, OrderBook, OrderBookLevel, Outcome
from quant_agent.exchange.base import ExchangeAdapter

logger = logging.getLogger(__name__)


class PolymarketAdapter(ExchangeAdapter):
    """Wraps py-clob-client for Polymarket CLOB operations."""

    def __init__(self, config: ExchangeConfig):
        self.config = config
        self._client: ClobClient | None = None

    @property
    def client(self) -> ClobClient:
        if self._client is None:
            raise RuntimeError("Not connected. Call connect() first.")
        return self._client

    async def connect(self) -> None:
        def _connect() -> ClobClient:
            client = ClobClient(
                host=self.config.host,
                key=self.config.private_key.get_secret_value(),
                chain_id=self.config.chain_id,
                signature_type=self.config.signature_type,
                funder=self.config.proxy_address or "",
            )
            client.set_api_creds(client.create_or_derive_api_creds())
            resp = client.get_ok()
            logger.info(f"Connected to Polymarket: {resp}")
            return client

        self._client = await asyncio.to_thread(_connect)

    async def disconnect(self) -> None:
        self._client = None

    async def get_balance(self) -> float:
        def _get():
            params = BalanceAllowanceParams(
                asset_type=0,  # COLLATERAL (USDC)
            )
            resp = self.client.get_balance_allowance(params)
            return float(resp.get("balance", 0))

        return await asyncio.to_thread(_get)

    async def fetch_markets(self, limit: int = 100) -> list[Market]:
        def _fetch():
            return self.client.get_markets()

        raw = await asyncio.to_thread(_fetch)
        markets = []

        data = raw if isinstance(raw, list) else raw.get("data", [])
        for m in data[:limit]:
            try:
                outcomes = []
                tokens = m.get("tokens", [])
                for i, token in enumerate(tokens):
                    outcomes.append(
                        Outcome(
                            outcome_id=token.get("token_id", f"{m['condition_id']}-{i}"),
                            label=token.get("outcome", f"Outcome {i}"),
                            price=float(token.get("price", 0)),
                            token_id=token.get("token_id"),
                        )
                    )

                end_date = None
                if m.get("end_date_iso"):
                    try:
                        end_date = datetime.fromisoformat(
                            m["end_date_iso"].replace("Z", "+00:00")
                        )
                    except (ValueError, TypeError):
                        pass

                markets.append(
                    Market(
                        market_id=m.get("condition_id", ""),
                        platform=Platform.POLYMARKET,
                        title=m.get("question", ""),
                        outcomes=tuple(outcomes),
                        volume_24h=float(m.get("volume_num_24hr", 0) or 0),
                        liquidity=float(m.get("liquidity_num_24hr", 0) or 0),
                        end_date=end_date,
                        url=f"https://polymarket.com/event/{m.get('slug', '')}",
                        slug=m.get("slug", ""),
                        condition_id=m.get("condition_id", ""),
                    )
                )
            except Exception as e:
                logger.debug(f"Skipping market: {e}")

        return markets

    async def fetch_order_book(self, token_id: str) -> OrderBook:
        def _fetch():
            return self.client.get_order_book(token_id)

        raw = await asyncio.to_thread(_fetch)

        bids = tuple(
            OrderBookLevel(price=float(b.get("price", 0)), size=float(b.get("size", 0)))
            for b in raw.get("bids", [])
        )
        asks = tuple(
            OrderBookLevel(price=float(a.get("price", 0)), size=float(a.get("size", 0)))
            for a in raw.get("asks", [])
        )

        return OrderBook(outcome_id=token_id, bids=bids, asks=asks)

    async def fetch_price(self, token_id: str) -> float:
        def _fetch():
            return self.client.get_midpoint(token_id)

        result = await asyncio.to_thread(_fetch)
        return float(result.get("mid", 0) if isinstance(result, dict) else result)

    async def place_limit_order(
        self, token_id: str, side: Side, price: float, size: float
    ) -> str:
        def _place():
            order_args = OrderArgs(
                token_id=token_id,
                price=price,
                size=size,
                side=BUY if side == Side.BUY else SELL,
            )
            signed = self.client.create_order(order_args)
            resp = self.client.post_order(signed, order_type=OrderType.GTC)
            return resp

        result = await asyncio.to_thread(_place)
        order_id = result.get("orderID", "") if isinstance(result, dict) else str(result)
        logger.info(f"Placed limit order: {side.value} {size}@{price} -> {order_id}")
        return order_id

    async def place_market_order(
        self, token_id: str, side: Side, amount_usdc: float
    ) -> str:
        def _place():
            mo_args = MarketOrderArgs(
                token_id=token_id,
                amount=amount_usdc,
                side=BUY if side == Side.BUY else SELL,
            )
            signed = self.client.create_market_order(mo_args)
            resp = self.client.post_order(signed, order_type=OrderType.FOK)
            return resp

        result = await asyncio.to_thread(_place)
        order_id = result.get("orderID", "") if isinstance(result, dict) else str(result)
        logger.info(f"Placed market order: {side.value} ${amount_usdc} -> {order_id}")
        return order_id

    async def cancel_order(self, order_id: str) -> bool:
        await asyncio.to_thread(self.client.cancel, order_id)
        return True

    async def cancel_all_orders(self) -> int:
        await asyncio.to_thread(self.client.cancel_all)
        logger.info("Cancelled all open orders")
        return -1

    async def fetch_open_orders(self) -> list[dict]:
        def _fetch():
            return self.client.get_orders()

        result = await asyncio.to_thread(_fetch)
        return result if isinstance(result, list) else result.get("data", [])
