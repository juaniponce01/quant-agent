from __future__ import annotations

import logging

import httpx

logger = logging.getLogger(__name__)


class TelegramSender:
    """Sends messages via Telegram Bot API."""

    API_URL = "https://api.telegram.org/bot{token}/sendMessage"

    def __init__(self, bot_token: str, chat_id: str):
        self.bot_token = bot_token
        self.chat_id = chat_id

    async def send(self, text: str) -> bool:
        url = self.API_URL.format(token=self.bot_token)
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    url,
                    json={
                        "chat_id": self.chat_id,
                        "text": text[:4096],  # Telegram message limit
                        "parse_mode": "HTML",
                    },
                    timeout=10.0,
                )
                resp.raise_for_status()
                return True
        except Exception as e:
            logger.error(f"Telegram send failed: {e}")
            return False
