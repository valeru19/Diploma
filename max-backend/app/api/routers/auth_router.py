"""
Роуты авторизации MAX mini app.

Поток: initData (HMAC) → при необходимости пароль деканата → JWT (cookie + Bearer).
POST /auth/max/token — выдача Bearer для Swagger Authorize.
"""

from typing import Annotated

from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials

from app.api.dependencies.auth import AUTH_BEARER_OPTIONAL, _extract_access_token
from app.api.dto.auth import (
    AuthSessionDTO,
    AuthTokenDTO,
    MaxInitAuthRequestDTO,
    MaxInitAuthResponseDTO,
    MaxPasswordAuthRequestDTO,
)
from app.api.rate_limiter import limiter, settings
from app.api.routers.dependencies import CURRENT_USER_DEPENDENCY
from app.api.services.auth_service import (
    AuthService,
    InvalidDeanPasswordException,
    InvalidInitDataException,
    PasswordAttemptBlockedException,
)
from app.core.auth_cookies import clear_auth_cookie, set_auth_cookie
from app.core.config import Settings
from app.models.user import User

router = APIRouter(
    prefix="/auth/max",
    tags=["Authentication"],
    route_class=DishkaRoute,
)


def _apply_session_cookie(
    request: Request,
    response: Response,
    issued,
    app_settings: Settings,
) -> None:
    """HttpOnly cookie для mini app; Bearer для Swagger — в теле /auth/max/token."""
    set_auth_cookie(response, issued.token, issued.expires_at, app_settings, request)


@router.post(
    "/token",
    response_model=AuthTokenDTO,
    summary="Login — получить access token (Bearer)",
    operation_id="auth_login_token",
    description=(
        "Логин для Swagger и API-клиентов: initData MAX + пароль деканата. "
        "Скопируйте access_token в Authorize → Bearer. Mini app по-прежнему может использовать cookie."
    ),
)
@limiter.limit(settings.auth_password_ip_rate_limit)
async def auth_token(
    request: Request,
    response: Response,
    payload: MaxPasswordAuthRequestDTO,
    service: FromDishka[AuthService],
    app_settings: FromDishka[Settings],
) -> AuthTokenDTO:
    """Выдаёт JWT в теле ответа (OAuth2-стиль) для заголовка Authorization: Bearer."""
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
    return AuthTokenDTO(access_token=issued.token, token_type="bearer")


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


@router.get("/me", response_model=AuthSessionDTO, summary="Текущий пользователь")
async def auth_me(
    service: FromDishka[AuthService],
    current_user: User = CURRENT_USER_DEPENDENCY,
) -> AuthSessionDTO:
    """Текущая сессия: User из get_current_user (Bearer или cookie)."""
    return service.session_from_user(current_user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def auth_logout(
    request: Request,
    response: Response,
    service: FromDishka[AuthService],
    app_settings: FromDishka[Settings],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(AUTH_BEARER_OPTIONAL)] = None,
) -> None:
    """Отзывает JWT (denylist) и удаляет HttpOnly cookie."""
    token = _extract_access_token(
        request,
        credentials,
        settings_auth_cookie_name=app_settings.auth_cookie_name,
    )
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
