"""
Точка входа FastAPI (MAX Broadcast Bot).

Сборка приложения:
- CORS с credentials для mini app (origin из CORS_ALLOW_ORIGINS).
- SlowAPI (Redis) — лимиты по IP; отдельно PasswordAttemptGuard на пароль деканата.
- Dishka DI — сервисы и репозитории в роутерах.
- Авторизация: публичные /auth/max/init|password|token и /health*; остальное — get_current_user (Bearer или cookie).

Продакшен: см. .env.example (AUTH_COOKIE_SECURE, STARTUP_BROADCAST_ENABLED=false, AUTH_SESSION_PROBE_ENABLED=false).
"""

from dishka.integrations.fastapi import setup_dishka
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routers.dependencies import AUTH_REQUIRED
from app.core.openapi_security import configure_openapi_bearer_security
from app.api.rate_limiter import configure_rate_limiter
from app.api.routers.auth_router import router as auth_router
from app.api.routers.broadcast_router import router as broadcast_router
from app.api.routers.chat_router import router as chat_router
from app.api.routers.delivery_router import router as delivery_router
from app.api.routers.health_router import router as health_router
from app.api.routers.media_router import router as media_router
from app.api.routers.message_router import router as message_router
from app.core.config import get_settings
from app.core.container import create_container
from app.core.lifespan import build_lifespan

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
configure_openapi_bearer_security(app)

app.include_router(auth_router)
app.include_router(broadcast_router, dependencies=AUTH_REQUIRED)
app.include_router(delivery_router, dependencies=AUTH_REQUIRED)
app.include_router(chat_router, dependencies=AUTH_REQUIRED)
app.include_router(message_router, dependencies=AUTH_REQUIRED)
app.include_router(media_router, dependencies=AUTH_REQUIRED)
app.include_router(health_router)
