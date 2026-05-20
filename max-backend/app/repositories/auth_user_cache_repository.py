"""
Кэш ORM-пользователя в Redis для fast path в AuthService.get_current_user.

Сериализуем только поля User (без relationships), TTL совпадает с типичным окном JWT.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from redis.asyncio import Redis


@dataclass(frozen=True, slots=True)
class CachedUserRecord:
    """Снимок User для восстановления без SELECT в PostgreSQL."""

    primary_key: int
    max_user_id: int
    username: str | None
    display_name: str | None
    password_verified: bool
    password_verified_at: datetime | None
    last_login_at: datetime | None
    created_at: datetime | None
    updated_at: datetime | None


class AuthUserCacheRepository:
    """
    Redis-кэш снимка User для fast path в AuthService.get_current_user.

    Ключ: auth:user:{primary_key}. TTL согласован с окном жизни JWT (см. container).
    """

    def __init__(self, redis: Redis, *, ttl_seconds: int = 300) -> None:
        self._redis = redis
        self._ttl_seconds = ttl_seconds

    @staticmethod
    def _key(user_primary_key: int) -> str:
        return f"auth:user:{user_primary_key}"

    async def get_by_user_pk(self, user_primary_key: int) -> CachedUserRecord | None:
        raw = await self._redis.get(self._key(user_primary_key))
        if raw is None:
            return None
        try:
            data = json.loads(raw.decode("utf-8") if isinstance(raw, bytes) else raw)
            return _record_from_dict(data)
        except (json.JSONDecodeError, KeyError, TypeError, ValueError):
            await self._redis.delete(self._key(user_primary_key))
            return None

    async def set_from_user_fields(self, *, fields: dict[str, Any]) -> None:
        user_pk = int(fields["primary_key"])
        payload = json.dumps(fields, default=_json_default)
        await self._redis.set(self._key(user_pk), payload, ex=self._ttl_seconds)

    async def delete_by_user_pk(self, user_primary_key: int) -> None:
        await self._redis.delete(self._key(user_primary_key))


def user_to_cache_fields(user: Any) -> dict[str, Any]:
    """Плоский dict из ORM User для записи в Redis."""
    return {
        "primary_key": user.primary_key,
        "max_user_id": user.max_user_id,
        "username": user.username,
        "display_name": user.display_name,
        "password_verified": user.password_verified,
        "password_verified_at": user.password_verified_at,
        "last_login_at": user.last_login_at,
        "created_at": getattr(user, "created_at", None),
        "updated_at": getattr(user, "updated_at", None),
    }


def _record_from_dict(data: dict[str, Any]) -> CachedUserRecord:
    return CachedUserRecord(
        primary_key=int(data["primary_key"]),
        max_user_id=int(data["max_user_id"]),
        username=data.get("username"),
        display_name=data.get("display_name"),
        password_verified=bool(data["password_verified"]),
        password_verified_at=_parse_dt(data.get("password_verified_at")),
        last_login_at=_parse_dt(data.get("last_login_at")),
        created_at=_parse_dt(data.get("created_at")),
        updated_at=_parse_dt(data.get("updated_at")),
    )


def _parse_dt(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(str(value))


def _json_default(value: Any) -> str:
    if isinstance(value, datetime):
        return value.isoformat()
    raise TypeError(f"Unsupported type for cache JSON: {type(value)!r}")
