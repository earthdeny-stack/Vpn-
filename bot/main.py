import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties

from .config import BOT_TOKEN, ADMIN_ID, DB_PATH, BOT_USERNAME
from .database import init_db, add_trusted_link

from .handlers import start as start_handler
from .handlers import profile as profile_handler
from .handlers import continue_flow as continue_handler
from .handlers import admin as admin_handler
from .handlers import common as common_handler

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def main():
    if not BOT_TOKEN:
        print("❌ BOT_TOKEN не задан! Создай .env из .env.example и вставь токен от @BotFather")
        return

    await init_db()
    # Создадим дефолтную доверенную ссылку Admin1 для админа, если её нет
    try:
        await add_trusted_link("Admin1", ADMIN_ID)
        print("[DB] Default trusted link Admin1 ensured")
    except Exception as e:
        print(f"[DB] trusted link seed error: {e}")

    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML)
    )
    dp = Dispatcher()

    dp.include_router(start_handler.router)
    dp.include_router(profile_handler.router)
    dp.include_router(continue_handler.router)
    dp.include_router(admin_handler.router)
    dp.include_router(common_handler.router)

    logger.info("🚀 Ember VPN Bot starting...")
    me = await bot.get_me()
    logger.info(f"Bot username: @{me.username} | ID: {me.id}")
    logger.info(f"Admin ID: {ADMIN_ID} | Deep link example: https://t.me/{me.username}?start=Admin1")

    # Удаляем вебхук и стартуем поллинг
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot stopped")
