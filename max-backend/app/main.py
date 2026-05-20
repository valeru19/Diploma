"""
Точка входа FastAPI (MAX Broadcast Bot).

Сборка приложения:
- CORS с credentials для mini app (origin из CORS_ALLOW_ORIGINS).
- SlowAPI (Redis) — лимиты по IP; отдельно PasswordAttemptGuard на пароль деканата.
- Dishka DI — сервисы и репозитории в роутерах.
- Авторизация: публичные /auth/max/init|password|token и /health*; остальное — get_current_user (Bearer или cookie).
- Доменные исключения → глобальные handlers (app/api/exception_handlers.py).

Продакшен: см. .env.example (AUTH_COOKIE_SECURE, STARTUP_BROADCAST_ENABLED=false, AUTH_SESSION_PROBE_ENABLED=false).
"""

from dishka.integrations.fastapi import setup_dishka
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.exception_handlers import register_exception_handlers
from app.api.rate_limiter import configure_rate_limiter
from app.api.routers.registry import api_router
from app.core.config import get_settings
from app.core.container import create_container
from app.core.lifespan import build_lifespan
from app.core.openapi_security import configure_openapi_bearer_security

container = create_container()
app = FastAPI(title="MAX Broadcast Bot", version="2.0.0", lifespan=build_lifespan(container))

settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allow_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

configure_rate_limiter(app)
setup_dishka(container, app)
register_exception_handlers(app)
configure_openapi_bearer_security(app)

app.include_router(api_router)
