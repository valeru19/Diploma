"""
Защита POST /auth/max/password от перебора пароля деканата.

Стратегия (только Redis, без изменения статуса пользователя в БД — нет риска
постоянной блокировки аккаунта и DoS по логинам):

1. Идентификатор цели — стабильный SHA-256 от max_user_id после валидации initData
   (сама initData меняется из-за auth_date, поэтому хэшировать её целиком нельзя).
2. Счётчик неудач с окном TTL (AUTH_PASSWORD_FAILURE_WINDOW_SECONDS).
3. Экспоненциальная задержка между попытками (AUTH_PASSWORD_BACKOFF_SECONDS).
4. Временная блокировка в Redis после AUTH_PASSWORD_MAX_ATTEMPTS ошибок.
5. При успешном входе все ключи для идентификатора удаляются.
"""

from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass

from redis.asyncio import Redis

from app.core.config import Settings

# Префиксы ключей Redis (отдельный namespace от jwt:revoked:).
_FAILURES_PREFIX = "auth:pwd:failures:"
_LOCKOUT_PREFIX = "auth:pwd:lockout:"
_BACKOFF_UNTIL_PREFIX = "auth:pwd:backoff_until:"


class PasswordAttemptBlockedError(Exception):
    """Попытка входа запрещена: lockout или ещё не истекла задержка backoff."""

    def __init__(self, *, retry_after_seconds: int, reason: str) -> None:
        self.retry_after_seconds = max(retry_after_seconds, 1)
        self.reason = reason
        super().__init__(reason)


@dataclass(frozen=True, slots=True)
class PasswordAttemptGuard:
    """
    Redis-хранилище лимитов попыток ввода пароля.

    Scope.APP — один экземпляр на процесс, общий Redis-клиент из DI.
    """

    redis: Redis
    settings: Settings

    @staticmethod
    def identity_from_max_user_id(max_user_id: int) -> str:
        """
        Ключ цели для лимитирования.

        Один пользователь MAX → один идентификатор, независимо от новой initData.
        """
        digest = hashlib.sha256(f"max_user_id:{max_user_id}".encode("utf-8")).hexdigest()
        return digest

    async def assert_can_attempt(self, identity: str) -> None:
        """
        Проверяет, можно ли принять попытку ввода пароля.

        Raises:
            PasswordAttemptBlockedError: активен lockout или backoff.
        """
        lockout_key = self._lockout_key(identity)
        if await self.redis.exists(lockout_key):
            ttl = await self.redis.ttl(lockout_key)
            raise PasswordAttemptBlockedError(
                retry_after_seconds=ttl if ttl and ttl > 0 else self.settings.auth_password_lockout_seconds,
                reason="lockout",
            )

        backoff_raw = await self.redis.get(self._backoff_until_key(identity))
        if backoff_raw is not None:
            try:
                allowed_from = int(backoff_raw.decode("utf-8"))
            except (AttributeError, ValueError):
                allowed_from = int(backoff_raw)
            now = int(time.time())
            if now < allowed_from:
                raise PasswordAttemptBlockedError(
                    retry_after_seconds=allowed_from - now,
                    reason="backoff",
                )

    async def record_failure(self, identity: str) -> int:
        """
        Учитывает неудачную попытку: INCR счётчика, backoff, при лимите — lockout.

        Returns:
            Текущее число неудач в окне.
        """
        failures_key = self._failures_key(identity)
        failure_count = int(await self.redis.incr(failures_key))
        if failure_count == 1:
            await self.redis.expire(failures_key, self.settings.auth_password_failure_window_seconds)

        backoff_schedule = self.settings.auth_password_backoff_seconds_list
        backoff_index = min(failure_count - 1, len(backoff_schedule) - 1)
        delay_seconds = backoff_schedule[backoff_index]
        allowed_from = int(time.time()) + delay_seconds
        await self.redis.set(
            self._backoff_until_key(identity),
            str(allowed_from).encode("utf-8"),
            ex=delay_seconds + self.settings.auth_password_failure_window_seconds,
        )

        if failure_count >= self.settings.auth_password_max_attempts:
            await self.redis.set(
                self._lockout_key(identity),
                b"1",
                ex=self.settings.auth_password_lockout_seconds,
            )
            # При lockout backoff не нужен — иначе assert_can_attempt вернёт backoff раньше lockout.
            await self.redis.delete(self._backoff_until_key(identity))

        return failure_count

    async def record_success(self, identity: str) -> None:
        """Сбрасывает счётчик, lockout и backoff после успешного входа."""
        pipe = self.redis.pipeline()
        pipe.delete(
            self._failures_key(identity),
            self._lockout_key(identity),
            self._backoff_until_key(identity),
        )
        await pipe.execute()

    def _failures_key(self, identity: str) -> str:
        return f"{_FAILURES_PREFIX}{identity}"

    def _lockout_key(self, identity: str) -> str:
        return f"{_LOCKOUT_PREFIX}{identity}"

    def _backoff_until_key(self, identity: str) -> str:
        return f"{_BACKOFF_UNTIL_PREFIX}{identity}"
