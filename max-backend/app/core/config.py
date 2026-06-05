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

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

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
    chat_catalog_sync_interval_sec: int = Field(
        default=60,
        alias="CHAT_CATALOG_SYNC_INTERVAL_SEC",
        description="Период авто-синхронизации каталога бесед из MAX (бот добавлен в беседу → она появляется в каталоге).",
    )
    startup_broadcast_text: str = Field(
        default="Бот запущен и готов к работе.",
        alias="STARTUP_BROADCAST_TEXT",
    )
    startup_broadcast_enabled: bool = Field(
        default=True,
        alias="STARTUP_BROADCAST_ENABLED",
        description="false в prod — не слать сообщение во все чаты при каждом рестарте API.",
    )
    auth_session_probe_enabled: bool = Field(
        default=False,
        alias="AUTH_SESSION_PROBE_ENABLED",
        description="true только для отладки cookie/ngrok; в prod держать false.",
    )
    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")
    database_url: str = Field(default="postgresql+asyncpg://maxbot:maxbot@localhost:5432/maxbot", alias="DATABASE_URL")
    auth_max_init_data_ttl_seconds: int = Field(default=3600, alias="AUTH_MAX_INIT_DATA_TTL_SECONDS")
    dean_access_password_sha256: str = Field(alias="DEAN_ACCESS_PASSWORD_SHA256")
    jwt_secret: str = Field(alias="JWT_SECRET")
    jwt_access_token_ttl_minutes: int = Field(default=480, alias="JWT_ACCESS_TOKEN_TTL_MINUTES")
    jwt_issuer: str = Field(default="max-broadcast-api", alias="JWT_ISSUER")
    jwt_audience: str = Field(default="max-broadcast-miniapp", alias="JWT_AUDIENCE")
    jwt_leeway_seconds: int = Field(
        default=60,
        alias="JWT_LEEWAY_SECONDS",
        description="Допуск рассинхрона часов при проверке iat/nbf/exp (секунды).",
    )
    auth_password_max_attempts: int = Field(default=5, alias="AUTH_PASSWORD_MAX_ATTEMPTS")
    auth_password_lockout_seconds: int = Field(default=900, alias="AUTH_PASSWORD_LOCKOUT_SECONDS")
    auth_password_failure_window_seconds: int = Field(
        default=900,
        alias="AUTH_PASSWORD_FAILURE_WINDOW_SECONDS",
    )
    auth_password_backoff_seconds: str = Field(
        default="1,5,30,300",
        alias="AUTH_PASSWORD_BACKOFF_SECONDS",
    )
    auth_password_ip_rate_limit: str = Field(
        default="15/minute",
        alias="AUTH_PASSWORD_IP_RATE_LIMIT",
    )
    cors_allow_origins: str = Field(default="http://localhost:5173", alias="CORS_ALLOW_ORIGINS")
    auth_cookie_name: str = Field(default="max_access_token", alias="AUTH_COOKIE_NAME")
    auth_cookie_secure: bool = Field(default=False, alias="AUTH_COOKIE_SECURE")
    auth_cookie_samesite: str = Field(default="lax", alias="AUTH_COOKIE_SAMESITE")
    auth_cookie_path: str = Field(
        default="/api",
        alias="AUTH_COOKIE_PATH",
        description="Path cookie; /api для Vite proxy (запросы идут на /api/...).",
    )
    delivery_schedule_min_future_seconds: int = Field(
        default=1,
        alias="DELIVERY_SCHEDULE_MIN_FUTURE_SECONDS",
    )
    delivery_max_chat_ids_per_request: int = Field(
        default=100,
        alias="DELIVERY_MAX_CHAT_IDS_PER_REQUEST",
    )
    media_upload_root: str = Field(default="storage/uploads", alias="MEDIA_UPLOAD_ROOT")
    media_upload_chunk_size: int = Field(default=65536, alias="MEDIA_UPLOAD_CHUNK_SIZE")
    media_image_max_bytes: int = Field(default=10 * 1024 * 1024, alias="MEDIA_IMAGE_MAX_BYTES")
    media_video_max_bytes: int = Field(default=50 * 1024 * 1024, alias="MEDIA_VIDEO_MAX_BYTES")
    media_audio_max_bytes: int = Field(default=20 * 1024 * 1024, alias="MEDIA_AUDIO_MAX_BYTES")
    media_file_max_bytes: int = Field(default=20 * 1024 * 1024, alias="MEDIA_FILE_MAX_BYTES")
    auth_admin_max_user_ids: str = Field(
        default="",
        alias="AUTH_ADMIN_MAX_USER_IDS",
        description="MAX user id администраторов через запятую (могут удалять любые сообщения).",
    )
    delivery_max_retries: int = Field(default=5, alias="DELIVERY_MAX_RETRIES")
    delivery_retry_backoff_max_seconds: int = Field(
        default=300,
        alias="DELIVERY_RETRY_BACKOFF_MAX_SECONDS",
    )
    delivery_attachment_post_upload_delay_image: float = Field(
        default=0.0,
        alias="DELIVERY_ATTACHMENT_POST_UPLOAD_DELAY_IMAGE",
    )
    delivery_attachment_post_upload_delay_file: float = Field(
        default=3.0,
        alias="DELIVERY_ATTACHMENT_POST_UPLOAD_DELAY_FILE",
        description="Пауза после upload doc/pdf в MAX перед отправкой (attachment.not.ready).",
    )
    delivery_attachment_post_upload_delay_audio: float = Field(
        default=1.5,
        alias="DELIVERY_ATTACHMENT_POST_UPLOAD_DELAY_AUDIO",
    )
    delivery_attachment_post_upload_delay_video: float = Field(
        default=2.0,
        alias="DELIVERY_ATTACHMENT_POST_UPLOAD_DELAY_VIDEO",
    )
    delivery_attachment_send_retry_delays: str = Field(
        default="2,5,10,15,25",
        alias="DELIVERY_ATTACHMENT_SEND_RETRY_DELAYS",
        description="Секунды между повторами POST /messages при attachment.not.ready (внутри одной задачи).",
    )
    delivery_attachment_not_ready_retry_min_seconds: int = Field(
        default=10,
        alias="DELIVERY_ATTACHMENT_NOT_READY_RETRY_MIN_SECONDS",
        description="Минимальный countdown Celery-retry при attachment.not.ready.",
    )
    media_max_upload_timeout_seconds: float = Field(
        default=120.0,
        alias="MEDIA_MAX_UPLOAD_TIMEOUT_SECONDS",
        description="Таймаут multipart upload в MAX (крупные docx).",
    )
    media_max_attachment_token_cache_ttl: int = Field(
        default=3600,
        alias="MEDIA_MAX_ATTACHMENT_TOKEN_CACHE_TTL",
        description="Секунды хранения token вложения в Redis для повторного использования в других чатах.",
    )
    delivery_attachment_multi_extra_seconds: float = Field(
        default=2.0,
        alias="DELIVERY_ATTACHMENT_MULTI_EXTRA_SECONDS",
        description="Устарело: см. DELIVERY_MULTI_MESSAGE_GAP_SECONDS.",
    )
    delivery_multi_message_gap_seconds: float = Field(
        default=1.0,
        alias="DELIVERY_MULTI_MESSAGE_GAP_SECONDS",
        description="Пауза между отдельными сообщениями MAX при 2+ вложениях в каталоге.",
    )

    @property
    def cors_allow_origins_list(self) -> list[str]:
        origins = [origin.strip() for origin in self.cors_allow_origins.split(",") if origin.strip()]
        # Desktop/web-клиент MAX (iframe) шлёт Origin https://web.max.ru
        for extra in ("https://maxbotpnipu.ru", "https://web.max.ru", "https://max.ru"):
            if extra not in origins:
                origins.append(extra)
        return origins

    @property
    def auth_admin_max_user_id_set(self) -> set[int]:
        if not self.auth_admin_max_user_ids.strip():
            return set()
        return {
            int(part.strip())
            for part in self.auth_admin_max_user_ids.split(",")
            if part.strip()
        }

    def is_admin_max_user_id(self, max_user_id: int) -> bool:
        return max_user_id in self.auth_admin_max_user_id_set

    @property
    def delivery_attachment_send_retry_delays_list(self) -> list[float]:
        """Паузы (сек) между попытками POST /messages при attachment.not.ready."""
        parts = [
            part.strip()
            for part in self.delivery_attachment_send_retry_delays.split(",")
            if part.strip()
        ]
        return [float(part) for part in parts] if parts else [2.0, 5.0, 10.0, 15.0, 25.0]

    @property
    def auth_password_backoff_seconds_list(self) -> list[int]:
        """Секунды ожидания после 1-й, 2-й, 3-й… неудачной попытки (через запятую в .env)."""
        parts = [part.strip() for part in self.auth_password_backoff_seconds.split(",") if part.strip()]
        return [int(part) for part in parts] if parts else [1, 5, 30, 300]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Возвращает кэшированную конфигурацию для кода вне DI-контейнера."""

    # Обязательные поля подставляются из .env / окружения (pydantic-settings), не из аргументов.
    return Settings()  # pyright: ignore[reportCallIssue]
