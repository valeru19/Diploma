"""
Юнит-тесты JwtTokenService (PyJWT).

Расположение рядом с auth_service — по соглашению команды для тестов домена авторизации.
Запуск: poetry run pytest app/api/services/test_jwt_token_service.py
"""

from __future__ import annotations

import time
from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.core.config import Settings
from app.core.jwt_token_service import JwtTokenError, JwtTokenService

# ---------------------------------------------------------------------------
# Вспомогательные константы и фабрики
# ---------------------------------------------------------------------------

_TEST_MAX_TOKEN = "test-max-token"
_TEST_JWT_SECRET = "test-jwt-secret-key-for-unit-tests-only"
_TEST_ISSUER = "test-issuer"
_TEST_AUDIENCE = "test-audience"


def _build_settings(**overrides: object) -> Settings:
    """
    Минимальный Settings для изолированных тестов JWT без .env на диске.

    Передайте только те поля, которые нужно изменить в конкретном сценарии.
    """
    base: dict[str, object] = {
        "max_token": _TEST_MAX_TOKEN,
        "dean_access_password_sha256": "00" * 32,
        "jwt_secret": _TEST_JWT_SECRET,
        "jwt_issuer": _TEST_ISSUER,
        "jwt_audience": _TEST_AUDIENCE,
        "jwt_leeway_seconds": 60,
        "jwt_access_token_ttl_minutes": 60,
    }
    base.update(overrides)
    return Settings(**base)  # type: ignore[arg-type]


def _build_service(**settings_overrides: object) -> JwtTokenService:
    return JwtTokenService(_build_settings(**settings_overrides))


# ---------------------------------------------------------------------------
# Сценарии: выпуск и валидация
# ---------------------------------------------------------------------------


def test_issue_and_decode_round_trip_preserves_claims() -> None:
    """Валидный токен после issue_access_token успешно декодируется со всеми claims."""
    settings = _build_settings()
    service = _build_service()

    issued = service.issue_access_token(user_primary_key=1, max_user_id=42)
    payload = service.decode_access_token(issued.token)

    assert payload["sub"] == "1"
    assert payload["max_user_id"] == 42
    assert payload["jti"] == issued.jti
    assert payload["iss"] == settings.jwt_issuer
    assert payload["aud"] == settings.jwt_audience


def test_decode_rejects_token_with_iat_in_far_future_when_leeway_zero() -> None:
    """
    «Токен из будущего»: iat/nbf на 10 минут вперёд при leeway=0 → JwtTokenError.

    Имитирует рассинхрон часов между сервером выпуска и сервером проверки.
    """
    settings = _build_settings(jwt_leeway_seconds=0)
    future_iat = int((datetime.now(UTC) + timedelta(minutes=10)).timestamp())

    manually_built_payload = {
        "sub": "1",
        "max_user_id": 1,
        "iat": future_iat,
        "nbf": future_iat,
        "exp": future_iat + 3600,
        "jti": "future-jti",
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
    }
    token = jwt.encode(manually_built_payload, settings.jwt_secret, algorithm="HS256")

    with pytest.raises(JwtTokenError):
        _build_service(jwt_leeway_seconds=0).decode_access_token(token)


def test_decode_rejects_tampered_audience_claim() -> None:
    """Подмена aud после выпуска токена должна отклоняться при verify_aud=True."""
    settings = _build_settings()
    service = _build_service()
    issued = service.issue_access_token(user_primary_key=1, max_user_id=1)

    payload_without_verification = jwt.decode(
        issued.token,
        settings.jwt_secret,
        algorithms=["HS256"],
        options={"verify_signature": False},
    )
    payload_without_verification["aud"] = "wrong-audience"
    tampered_token = jwt.encode(
        payload_without_verification,
        settings.jwt_secret,
        algorithm="HS256",
    )

    with pytest.raises(JwtTokenError):
        service.decode_access_token(tampered_token)


def test_leeway_allows_minor_clock_skew_on_iat_and_nbf() -> None:
    """При leeway=120 токен с iat/nbf +30 с относительно now всё ещё принимается."""
    settings = _build_settings(jwt_leeway_seconds=120)
    now_unix = int(time.time())

    payload_with_skew = {
        "sub": "1",
        "max_user_id": 1,
        "iat": now_unix + 30,
        "nbf": now_unix + 30,
        "exp": now_unix + 3600,
        "jti": "skew-jti",
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
    }
    token = jwt.encode(payload_with_skew, settings.jwt_secret, algorithm="HS256")

    decoded = _build_service(jwt_leeway_seconds=120).decode_access_token(token)
    assert decoded["jti"] == "skew-jti"
