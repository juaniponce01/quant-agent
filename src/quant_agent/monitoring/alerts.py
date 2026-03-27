from __future__ import annotations

import logging

from quant_agent.config import MonitoringConfig
from quant_agent.core.models import Trade
from quant_agent.monitoring.telegram import TelegramSender

logger = logging.getLogger(__name__)

LEVEL_PREFIX = {
    "CRITICAL": "CRITICAL",
    "ERROR": "ERROR",
    "TRADE": "TRADE",
    "INFO": "INFO",
}


class AlertDispatcher:
    """Routes alerts to configured channels."""

    def __init__(self, config: MonitoringConfig):
        self.config = config
        self._telegram: TelegramSender | None = None

        if config.bot_token and config.chat_id:
            self._telegram = TelegramSender(
                bot_token=config.bot_token.get_secret_value(),
                chat_id=config.chat_id,
            )

    async def _dispatch(self, level: str, message: str) -> None:
        prefix = LEVEL_PREFIX.get(level, level)
        full_msg = f"[{prefix}] {message}"

        log_fn = {
            "CRITICAL": logger.critical,
            "ERROR": logger.error,
            "TRADE": logger.info,
            "INFO": logger.info,
        }.get(level, logger.info)
        log_fn(full_msg)

        if self._telegram:
            await self._telegram.send(full_msg)

    async def send_info(self, message: str) -> None:
        await self._dispatch("INFO", message)

    async def send_error(self, message: str) -> None:
        await self._dispatch("ERROR", message)

    async def send_critical(self, message: str) -> None:
        await self._dispatch("CRITICAL", message)

    async def send_trade(self, trade: Trade) -> None:
        msg = (
            f"{trade.side.value.upper()} {trade.shares:.2f} shares "
            f"@ ${trade.price:.4f}\n"
            f"Market: {trade.market_title}\n"
            f"Outcome: {trade.outcome_label}\n"
            f"Strategy: {trade.strategy}\n"
            f"Size: ${trade.size_usdc:.2f}"
        )
        await self._dispatch("TRADE", msg)
