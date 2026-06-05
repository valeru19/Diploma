"""HttpOnly cookie для access JWT (вместо localStorage на клиенте)."""

from __future__ import annotations

import time

from fastapi import Request, Response

from urllib.parse import urlparse

from app.core.config import Settings


def _request_is_https(request: Request | None) -> bool:
    if request is None:
        return False
    proto = request.headers.get("x-forwarded-proto", "").split(",")[0].strip().lower()
    if proto == "https":
        return True
    if request.headers.get("x-forwarded-ssl", "").lower() in {"on", "1", "true"}:
        return True
    origin = request.headers.get("origin", "")
    if origin.startswith("https://"):
        return True
    referer = request.headers.get("referer", "")
    return referer.startswith("https://")


def _cookie_secure(settings: Settings, request: Request | None) -> bool:
    """Secure обязателен для HTTPS (ngrok); иначе браузер не сохранит cookie."""
    if settings.auth_cookie_secure:
        return True
    return _request_is_https(request)


def _is_cross_site_cookie_context(request: Request | None) -> bool:
    """Mini app в iframe desktop MAX: Origin web.max.ru, Host — наш домен."""
    if request is None:
        return False
    origin = request.headers.get("origin", "").strip()
    if not origin:
        return False
    parsed = urlparse(origin)
    origin_host = (parsed.hostname or "").lower()
    if not origin_host:
        return False
    request_host = (request.headers.get("host") or "").split(":")[0].lower()
    return bool(request_host) and origin_host != request_host


def _cookie_samesite(settings: Settings, request: Request | None, secure: bool) -> str:
    """
    SameSite из .env; для HTTPS и iframe (desktop) — none + Secure.
    """
    configured = settings.auth_cookie_samesite.strip().lower()
    if configured == "none":
        return "none"
    if secure and (_is_cross_site_cookie_context(request) or _request_is_https(request)):
        return "none"
    return configured


def set_auth_cookie(
    response: Response,
    access_token: str,
    expires_at_unix: int,
    settings: Settings,
    request: Request | None = None,
) -> None:
    secure = _cookie_secure(settings, request)
    max_age = max(expires_at_unix - int(time.time()), 1)
    response.set_cookie(
        key=settings.auth_cookie_name,
        value=access_token,
        max_age=max_age,
        httponly=True,
        secure=secure,
        samesite=_cookie_samesite(settings, request, secure),
        path=settings.auth_cookie_path,
    )


def clear_auth_cookie(response: Response, settings: Settings, request: Request | None = None) -> None:
    secure = _cookie_secure(settings, request)
    response.delete_cookie(
        key=settings.auth_cookie_name,
        path=settings.auth_cookie_path,
        httponly=True,
        secure=secure,
        samesite=_cookie_samesite(settings, request, secure),
    )
