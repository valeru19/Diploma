"""
Выпуск и проверка access JWT через PyJWT.

Проверяются exp, iat, nbf, iss, aud; для рассинхрона часов между серверами
используется leeway (см. JWT_LEEWAY_SECONDS). Каждый токен содержит jti для denylist в Redis.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt

from app.core.config import Settings


class JwtTokenError(Exception):
    """Токен отсутствует, просрочен, с неверной подписью или отозван (после decode)."""


@dataclass(frozen=True, slots=True)
class IssuedAccessToken:
    """Результат выпуска токена: строка для клиента и метаданные для отзыва."""

    token: str
    jti: str
    expires_at: int


class JwtTokenService:
    """
    Сервис access-токенов (HS256).

    Используется в AuthService при логине и в get_current_user при запросах к API.
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._algorithm = "HS256"

    def issue_access_token(
        self,
        user_primary_key: int,
        max_user_id: int,
        *,
        role: str = "dean_operator",
        student_roster_pk: int | None = None,
    ) -> IssuedAccessToken:
        now = datetime.now(UTC)
        iat = int(now.timestamp())
        ttl_seconds = self._settings.jwt_access_token_ttl_minutes * 60
        exp = iat + ttl_seconds
        jti = str(uuid.uuid4())

        payload = {
            "sub": str(user_primary_key),
            "max_user_id": max_user_id,
            "role": role,
            "iat": iat,
            "nbf": iat,
            "exp": exp,
            "jti": jti,
            "iss": self._settings.jwt_issuer,
            "aud": self._settings.jwt_audience,
        }
        if student_roster_pk is not None:
            payload["student_roster_pk"] = student_roster_pk
        token = jwt.encode(
            payload,
            self._settings.jwt_secret,
            algorithm=self._algorithm,
            headers={"typ": "JWT"},
        )
        if isinstance(token, bytes):
            token = token.decode("utf-8")

        return IssuedAccessToken(token=token, jti=jti, expires_at=exp)

    def decode_access_token(self, token: str) -> dict[str, Any]:
        """
        Декодирует и валидирует JWT.

        Отклоняет токены «из будущего»: iat/nbf позже текущего времени сервера
        (с учётом leeway). PyJWT также проверяет exp и подпись.
        """
        try:
            payload = jwt.decode(
                token,
                self._settings.jwt_secret,
                algorithms=[self._algorithm],
                audience=self._settings.jwt_audience,
                issuer=self._settings.jwt_issuer,
                leeway=timedelta(seconds=self._settings.jwt_leeway_seconds),
                options={
                    "require": ["exp", "iat", "nbf", "sub", "jti"],
                    "verify_aud": True,
                    "verify_iss": True,
                },
            )
        except jwt.PyJWTError as exc:
            raise JwtTokenError(str(exc)) from exc

        if "max_user_id" not in payload:
            raise JwtTokenError("max_user_id claim is missing")

        return payload
