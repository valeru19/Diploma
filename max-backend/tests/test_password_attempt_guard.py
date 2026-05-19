"""
Юнит-тесты PasswordAttemptGuard (Redis-лимиты пароля деканата).

Используется упрощённый in-memory Redis, чтобы тесты не требовали живого сервера.

Запуск: poetry run pytest tests/test_password_attempt_guard.py
"""

from __future__ import annotations

import time
from typing import Any

import pytest

from app.core.config import Settings
from app.core.password_attempt_guard import PasswordAttemptBlockedError, PasswordAttemptGuard

# ---------------------------------------------------------------------------
# In-memory fake Redis (async API, минимально необходимый guard)
# ---------------------------------------------------------------------------


class _FakePipeline:
    def __init__(self, redis: "_FakeAsyncRedis") -> None:
        self._redis = redis
        self._ops: list[tuple[str, tuple[Any, ...]]] = []

    def delete(self, *keys: str) -> None:
        self._ops.append(("delete", keys))

    async def execute(self) -> list[int]:
        results: list[int] = []
        for op, args in self._ops:
            if op == "delete":
                results.append(await self._redis.delete(*args))
        return results


class _FakeAsyncRedis:
    def __init__(self) -> None:
        self._strings: dict[str, bytes] = {}
        self._expires_at: dict[str, float] = {}

    def _purge_expired(self, key: str) -> None:
        expires = self._expires_at.get(key)
        if expires is not None and time.time() >= expires:
            self._strings.pop(key, None)
            self._expires_at.pop(key, None)

    async def exists(self, key: str) -> int:
        self._purge_expired(key)
        return 1 if key in self._strings else 0

    async def ttl(self, key: str) -> int:
        self._purge_expired(key)
        expires = self._expires_at.get(key)
        if expires is None:
            return -1
        remaining = int(expires - time.time())
        return max(remaining, 1)

    async def get(self, key: str) -> bytes | None:
        self._purge_expired(key)
        return self._strings.get(key)

    async def set(self, key: str, value: bytes | str, ex: int | None = None) -> None:
        if isinstance(value, str):
            value = value.encode("utf-8")
        self._strings[key] = value
        if ex is not None:
            self._expires_at[key] = time.time() + ex

    async def incr(self, key: str) -> int:
        self._purge_expired(key)
        current = int(self._strings.get(key, b"0")) + 1
        self._strings[key] = str(current).encode("utf-8")
        return current

    async def expire(self, key: str, seconds: int) -> None:
        self._expires_at[key] = time.time() + seconds

    async def delete(self, *keys: str) -> int:
        removed = 0
        for key in keys:
            if key in self._strings:
                removed += 1
            self._strings.pop(key, None)
            self._expires_at.pop(key, None)
        return removed

    def pipeline(self) -> _FakePipeline:
        return _FakePipeline(self)


def _guard(
    *,
    max_attempts: int = 5,
    lockout_seconds: int = 900,
    backoff: str = "1,5,30,300",
) -> PasswordAttemptGuard:
    settings = Settings(
        max_token="t",
        dean_access_password_sha256="00" * 32,
        jwt_secret="jwt-test-secret",
        auth_password_max_attempts=max_attempts,
        auth_password_lockout_seconds=lockout_seconds,
        auth_password_failure_window_seconds=900,
        auth_password_backoff_seconds=backoff,
    )  # type: ignore[arg-type]
    return PasswordAttemptGuard(redis=_FakeAsyncRedis(), settings=settings)


# ---------------------------------------------------------------------------
# Сценарии
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_success_clears_failure_counter() -> None:
    identity = PasswordAttemptGuard.identity_from_max_user_id(1001)
    guard = _guard(max_attempts=3)

    await guard.record_failure(identity)
    await guard.record_failure(identity)
    await guard.record_success(identity)

    await guard.assert_can_attempt(identity)


@pytest.mark.asyncio
async def test_lockout_after_max_failures() -> None:
    identity = PasswordAttemptGuard.identity_from_max_user_id(2002)
    guard = _guard(max_attempts=3, lockout_seconds=60)

    for _ in range(3):
        await guard.record_failure(identity)

    with pytest.raises(PasswordAttemptBlockedError, match="lockout"):
        await guard.assert_can_attempt(identity)


@pytest.mark.asyncio
async def test_backoff_blocks_until_timestamp_passes() -> None:
    identity = PasswordAttemptGuard.identity_from_max_user_id(3003)
    guard = _guard(max_attempts=100, backoff="60")

    await guard.record_failure(identity)

    with pytest.raises(PasswordAttemptBlockedError) as exc_info:
        await guard.assert_can_attempt(identity)

    assert exc_info.value.reason == "backoff"
    assert exc_info.value.retry_after_seconds >= 1
