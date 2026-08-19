from __future__ import annotations

import logging

from aiogram import Bot
from telethon import TelegramClient

from .config import Settings

logger = logging.getLogger(__name__)


class FavoritesService:
    """Mirror cards either to personal Saved Messages or to a bot-managed chat.

    The MTProto client is intentionally scoped to the special ``me`` peer. It does
    not resolve or communicate with third-party bots/channels.
    """

    def __init__(self, bot: Bot, settings: Settings):
        self.bot = bot
        self.settings = settings
        self.user_client: TelegramClient | None = None

    async def connect(self) -> None:
        api_id = self.settings.telegram_api_id
        api_hash = self.settings.telegram_api_hash
        if bool(api_id) != bool(api_hash):
            raise RuntimeError("TELEGRAM_API_ID and TELEGRAM_API_HASH must be configured together")
        if not api_id or not api_hash:
            return

        client = TelegramClient(str(self.settings.telegram_session_path), api_id, api_hash)
        await client.connect()
        if not await client.is_user_authorized():
            await client.disconnect()
            raise RuntimeError(
                "Telegram account session is not authorized. Run: python -m app.telegram_login"
            )
        self.user_client = client
        me = await client.get_me()
        logger.info("Saved Messages enabled for Telegram account id=%s", me.id)

    @property
    def enabled(self) -> bool:
        return self.user_client is not None or self.settings.favorites_chat_id is not None

    @property
    def mode(self) -> str:
        if self.user_client:
            return "saved_messages"
        if self.settings.favorites_chat_id:
            return "bot_chat"
        return "disabled"

    async def send(self, text: str) -> int | None:
        if self.user_client:
            # Hard-coded "me" prevents this component from messaging other peers.
            message = await self.user_client.send_message("me", text, parse_mode="html")
            return int(message.id)
        if self.settings.favorites_chat_id:
            message = await self.bot.send_message(self.settings.favorites_chat_id, text)
            return message.message_id
        return None

    async def edit(self, message_id: int, text: str) -> None:
        if self.user_client:
            message = await self.user_client.get_messages("me", ids=message_id)
            if not message:
                raise RuntimeError(f"Saved Messages card {message_id} was not found")
            await message.edit(text, parse_mode="html")
            return
        if self.settings.favorites_chat_id:
            await self.bot.edit_message_text(
                text, chat_id=self.settings.favorites_chat_id, message_id=message_id
            )

    async def close(self) -> None:
        if self.user_client:
            await self.user_client.disconnect()
            self.user_client = None
