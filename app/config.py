from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    bot_token: str = Field(min_length=10)
    admin_id: int = 7880558062
    access_password: str = "Ember14"
    database_path: Path = Path("vpn_bot.db")
    favorites_chat_id: int | None = None
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-2.0-flash"
    trial_duration_hours: int = Field(default=72, ge=1, le=24 * 365)

    @field_validator("favorites_chat_id", mode="before")
    @classmethod
    def blank_chat_id_is_none(cls, value: object) -> object:
        return None if value == "" else value
