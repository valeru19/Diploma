"""
Denylist (blocklist) отозванных JWT по jti в Redis.

При logout jti кладётся в Redis с TTL = оставшееся время жизни токена (exp - now),
чтобы ключи не копились после истечения токена.
"""

from __future__ import annotations

import time

from redis.asyncio import Redis

_REDIS_KEY_PREFIX = "jwt:revoked:"


class TokenRevocationStore:
    """Проверка и запись отозванных jti; Scope.APP, общий Redis-клиент."""

    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    def _key(self, jti: str) -> str:
        return f"{_REDIS_KEY_PREFIX}{jti}"

    async def revoke(self, jti: str, expires_at_unix: int) -> None:
        """Помечает jti отозванным до момента exp токена."""
        ttl_seconds = max(expires_at_unix - int(time.time()), 1)
        await self._redis.set(self._key(jti), b"1", ex=ttl_seconds)

    async def is_revoked(self, jti: str) -> bool:
        return bool(await self._redis.exists(self._key(jti)))
