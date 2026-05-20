"""Health-check для Docker и балансировщика: liveness и readiness."""

from collections.abc import Awaitable
from typing import cast

from fastapi import APIRouter, Response, status
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import get_settings

router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> dict:
    """
    Liveness: процесс жив (не проверяет БД/Redis).

    Используйте в Docker healthcheck, если readiness недоступен.
    """
    return {"status": "ok"}


@router.get("/health/ready")
async def readiness(response: Response) -> dict:
    """
    Readiness: PostgreSQL и Redis доступны.

    При сбое зависимости — HTTP 503 (оркестратор не направляет трафик).
    """
    settings = get_settings()
    checks: dict[str, str] = {}
    ok = True

    engine = create_async_engine(settings.database_url, pool_pre_ping=True)
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        checks["postgres"] = "ok"
    except Exception as exc:
        checks["postgres"] = str(exc)[:200]
        ok = False
    finally:
        await engine.dispose()

    redis = Redis.from_url(settings.redis_url, decode_responses=True)
    try:
        pong = await cast(Awaitable[bool], redis.ping())
        checks["redis"] = "ok" if pong else "no pong"
        if not pong:
            ok = False
    except Exception as exc:
        checks["redis"] = str(exc)[:200]
        ok = False
    finally:
        await redis.aclose()

    body = {"status": "ready" if ok else "degraded", "checks": checks}
    if not ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return body
