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
    max_long_polling_enabled: bool = Field(default=False, alias="MAX_LONG_POLLING_ENABLED")
    api_rate_limit_read: str = Field(default="120/minute", alias="API_RATE_LIMIT_READ")
    api_rate_limit_write: str = Field(default="30/minute", alias="API_RATE_LIMIT_WRITE")
    celery_queue_poll_interval_sec: int = Field(default=5, alias="CELERY_QUEUE_POLL_INTERVAL_SEC")
    celery_dispatch_batch_size: int = Field(default=100, alias="CELERY_DISPATCH_BATCH_SIZE")
    startup_broadcast_text: str = Field(
        default="Бот запущен и готов к работе.",
        alias="STARTUP_BROADCAST_TEXT",
    )
    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")
    database_url: str = Field(default="postgresql+asyncpg://maxbot:maxbot@localhost:5432/maxbot", alias="DATABASE_URL")
    auth_max_init_data_ttl_seconds: int = Field(default=3600, alias="AUTH_MAX_INIT_DATA_TTL_SECONDS")
    dean_access_password_sha256: str = Field(alias="DEAN_ACCESS_PASSWORD_SHA256")
    jwt_secret: str = Field(alias="JWT_SECRET")
    jwt_access_token_ttl_minutes: int = Field(default=480, alias="JWT_ACCESS_TOKEN_TTL_MINUTES")
    cors_allow_origins: str = Field(default="http://localhost:5173", alias="CORS_ALLOW_ORIGINS")

    @property
    def cors_allow_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_allow_origins.split(",") if origin.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Возвращает кэшированную конфигурацию для кода вне DI-контейнера."""

    return Settings()
