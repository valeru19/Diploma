"""
Контекст текущего HTTP-запроса (contextvars).

Используется после успешной авторизации: ID пользователя доступен в логах и сервисах
без повторного decode JWT.
"""

from __future__ import annotations

from contextvars import ContextVar

_current_user_id: ContextVar[int | None] = ContextVar("current_user_id", default=None)


def set_current_user_id(user_primary_key: int) -> None:
    """Сохраняет primary_key User на время обработки запроса."""
    _current_user_id.set(user_primary_key)


def get_current_user_id() -> int | None:
    """Возвращает ID из контекста или None, если авторизация ещё не проходила."""
    return _current_user_id.get()
