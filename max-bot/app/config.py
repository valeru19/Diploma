from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Config-нода приложения.

    Pydantic Settings читает значения из `.env` и системного окружения. В коде
    ниже оставлены только параметры, которые реально нужны текущему каркасу:
    MAX API, логирование, rate limit, текст стартового сообщения и подключения
    к Redis/PostgreSQL.
    """

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    max_token: str = Field(alias="MAX_TOKEN")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    max_api_base_url: str = Field(default="https://platform-api.max.ru", alias="MAX_API_BASE_URL")
    max_request_timeout: float = Field(default=10.0, alias="MAX_REQUEST_TIMEOUT")
    max_broadcast_rps: float = Field(default=10.0, alias="MAX_BROADCAST_RPS")
    startup_broadcast_text: str = Field(
        default="Бот запущен и готов к работе.",
        alias="STARTUP_BROADCAST_TEXT",
    )
    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")
    database_url: str = Field(default="postgresql+asyncpg://maxbot:maxbot@localhost:5432/maxbot", alias="DATABASE_URL")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Возвращает кэшированную конфигурацию для кода вне DI-контейнера."""

    return Settings()
