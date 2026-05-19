"""
Роуты авторизации MAX mini app.

Поток: initData (HMAC) → при необходимости пароль деканата → HttpOnly cookie с JWT.
Logout отзывает jti в Redis и очищает cookie.
"""

from typing import Annotated

from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.api.dependencies.auth import require_access_token
from app.api.dto.auth import AuthSessionDTO, MaxInitAuthRequestDTO, MaxInitAuthResponseDTO, MaxPasswordAuthRequestDTO
from app.api.rate_limiter import limiter, settings
from app.api.services.auth_service import (
    AuthService,
    InvalidDeanPasswordException,
    InvalidInitDataException,
    PasswordAttemptBlockedException,
)
from app.core.auth_cookies import clear_auth_cookie, set_auth_cookie
from app.core.config import Settings

router = APIRouter(
    prefix="/auth/max",
    tags=["auth"],
    route_class=DishkaRoute,
)

_logout_bearer = HTTPBearer(auto_error=False)


def _apply_session_cookie(
    request: Request,
    response: Response,
    issued,
    app_settings: Settings,
) -> None:
    """Выставляет HttpOnly cookie; Secure/SameSite подстраиваются под HTTPS/ngrok в set_auth_cookie."""
    set_auth_cookie(response, issued.token, issued.expires_at, app_settings, request)


@router.get("/session-probe")
async def auth_session_probe(
    request: Request,
    app_settings: FromDishka[Settings],
) -> dict:
    """
    Диагностика cookie (только при AUTH_SESSION_PROBE_ENABLED=true).

    В prod по умолчанию отключено — не раскрывать имена cookie и заголовки прокси.
    """
    if not app_settings.auth_session_probe_enabled:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    name = app_settings.auth_cookie_name
    return {
        "cookie_names": list(request.cookies.keys()),
        "has_auth_cookie": name in request.cookies,
        "forwarded_proto": request.headers.get("x-forwarded-proto"),
        "origin": request.headers.get("origin"),
    }


@router.get("/me", response_model=AuthSessionDTO)
async def auth_me(
    service: FromDishka[AuthService],
    payload: dict = Depends(require_access_token),
) -> AuthSessionDTO:
    """Текущая сессия по HttpOnly cookie (без чтения JWT в JavaScript)."""
    return service.session_from_payload(payload)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def auth_logout(
    request: Request,
    response: Response,
    service: FromDishka[AuthService],
    app_settings: FromDishka[Settings],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_logout_bearer)] = None,
) -> None:
    """Отзывает JWT (denylist) и удаляет HttpOnly cookie."""
    cookie_token = request.cookies.get(app_settings.auth_cookie_name)
    token = cookie_token or (credentials.credentials if credentials else None)
    if token:
        await service.revoke_access_token(token)
    clear_auth_cookie(response, app_settings, request)


@router.post("/init", response_model=MaxInitAuthResponseDTO)
async def auth_init_data(
    request: Request,
    payload: MaxInitAuthRequestDTO,
    response: Response,
    service: FromDishka[AuthService],
    app_settings: FromDishka[Settings],
) -> MaxInitAuthResponseDTO:
    """
    Первый шаг входа: проверка initData.

    Если пользователь уже проходил пароль — cookie с JWT; иначе password_required=true.
    """
    try:
        result, issued = await service.authenticate_init_data(payload.init_data)
    except InvalidInitDataException as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid MAX initData") from exc

    if issued is not None:
        _apply_session_cookie(request, response, issued, app_settings)
    return result


@router.post("/password", response_model=MaxInitAuthResponseDTO)
@limiter.limit(settings.auth_password_ip_rate_limit)
async def auth_with_password(
    request: Request,
    payload: MaxPasswordAuthRequestDTO,
    response: Response,
    service: FromDishka[AuthService],
    app_settings: FromDishka[Settings],
) -> MaxInitAuthResponseDTO:
    """Проверка пароля: cookie-сессия + PasswordAttemptGuard по max_user_id."""
    _ = request
    try:
        issued = await service.authenticate_with_password(payload.init_data, payload.password)
    except InvalidInitDataException as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid MAX initData") from exc
    except InvalidDeanPasswordException as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid access password") from exc
    except PasswordAttemptBlockedException as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many password attempts",
            headers={"Retry-After": str(exc.retry_after_seconds)},
        ) from exc

    _apply_session_cookie(request, response, issued, app_settings)
    return MaxInitAuthResponseDTO(password_required=False, authenticated=True)
