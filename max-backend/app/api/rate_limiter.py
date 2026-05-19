"""Глобальный SlowAPI: лимиты запросов по IP через Redis (отдельно от PasswordAttemptGuard)."""

from fastapi import FastAPI
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.extension import _rate_limit_exceeded_handler
from slowapi.util import get_remote_address

from app.core.config import get_settings

settings = get_settings()

# Глобальный SlowAPI: ключ = IP клиента (get_remote_address), окна в Redis.
# Это не заменяет лимит по пользователю на /auth/max/password — там отдельно
# PasswordAttemptGuard (max_user_id + backoff + lockout). IP-лимит лишь срезает
# массовый flood с одного адреса; перебор пароля по разным IP закрывается guard.
limiter = Limiter(
    key_func=get_remote_address,
    storage_uri=settings.redis_url,
    strategy="fixed-window",
)


def configure_rate_limiter(app: FastAPI) -> None:
    """Подключает SlowAPI limiter к приложению FastAPI."""
    # app.state.limiter: доступ limiter внутри роутов и middleware.
    app.state.limiter = limiter
    # Handler конвертирует RateLimitExceeded в стандартный HTTP-ответ 429.
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
