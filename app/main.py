import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from .ai import GeminiAnalyzer
from .config import Settings
from .db import Database
from .favorites import FavoritesService
from .handlers import router

logger = logging.getLogger(__name__)


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    settings = Settings()
    db = Database(settings.database_path)
    await db.init(settings.admin_id)

    bot = Bot(settings.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    favorites = FavoritesService(bot, settings)
    try:
        await favorites.connect()
        logger.info("Favorites storage mode: %s", favorites.mode)

        dispatcher = Dispatcher()
        dispatcher.include_router(router)
        container = {
            "db": db,
            "settings": settings,
            "ai": GeminiAnalyzer(settings.gemini_api_key, settings.gemini_model),
            "favorites": favorites,
        }
        await dispatcher.start_polling(bot, container=container)
    finally:
        await favorites.close()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
