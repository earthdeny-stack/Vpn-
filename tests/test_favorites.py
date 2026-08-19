from types import SimpleNamespace
from unittest.mock import AsyncMock

from app.favorites import FavoritesService


def settings(**overrides):
    values = {
        "telegram_api_id": None,
        "telegram_api_hash": None,
        "telegram_session_path": "unused",
        "favorites_chat_id": None,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


async def test_disabled_favorites_is_noop():
    service = FavoritesService(AsyncMock(), settings())
    await service.connect()
    assert service.mode == "disabled"
    assert await service.send("test") is None


async def test_bot_chat_fallback_sends_and_edits():
    bot = AsyncMock()
    bot.send_message.return_value.message_id = 42
    service = FavoritesService(bot, settings(favorites_chat_id=-100123))

    await service.connect()
    assert service.mode == "bot_chat"
    assert await service.send("<b>card</b>") == 42
    await service.edit(42, "<b>edited</b>")

    bot.send_message.assert_awaited_once_with(-100123, "<b>card</b>")
    bot.edit_message_text.assert_awaited_once_with(
        "<b>edited</b>", chat_id=-100123, message_id=42
    )
