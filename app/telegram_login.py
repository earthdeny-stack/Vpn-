"""One-time local authorization for personal Telegram Saved Messages.

Run this module in a trusted terminal. Login codes and optional 2FA passwords are
read interactively and are never written by this application; Telethon stores only
its reusable local session file.
"""

import asyncio
import getpass

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from telethon import TelegramClient


class LoginSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    telegram_api_id: int = Field(gt=0)
    telegram_api_hash: str = Field(min_length=10)
    telegram_session_path: str = "telegram-account"


async def main() -> None:
    settings = LoginSettings()
    client = TelegramClient(
        settings.telegram_session_path,
        settings.telegram_api_id,
        settings.telegram_api_hash,
    )
    phone = input("Telegram phone number (international format): ").strip()
    await client.start(
        phone=phone,
        code_callback=lambda: getpass.getpass("Login code: ").strip(),
        password=lambda: getpass.getpass("Telegram 2FA password (if requested): "),
    )
    me = await client.get_me()
    print(f"Authorized account ID {me.id}. Session saved locally; do not share it.")
    await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
