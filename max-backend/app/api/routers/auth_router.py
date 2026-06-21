"""
Роуты авторизации MAX mini app.

Поток: initData (HMAC) → при необходимости пароль деканата → JWT (cookie + Bearer).
POST /auth/max/token — выдача Bearer для Swagger Authorize.
"""

from typing import Annotated

from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, Depends, Request, Response, status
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
from app.api.services.auth_service import AuthService
from app.core.auth_cookies import clear_auth_cookie, set_auth_cookie
from app.core.config import Settings
from app.core.exceptions import SessionProbeDisabledException
from app.core.jwt_token_service import IssuedAccessToken
from app.models.user import User

router = APIRouter(
    prefix="/auth/max",
    tags=["Authentication"],
    route_class=DishkaRoute,
)


def _apply_session_cookie(
    request: Request,
    response: Response,
    issued: IssuedAccessToken,
    app_settings: Settings,
) -> None:
    """HttpOnly cookie для mini app; Bearer для Swagger — в теле /auth/max/token."""
    set_auth_cookie(response, issued.token, issued.expires_at, app_settings, request)


def _with_access_token(
    result: MaxInitAuthResponseDTO,
    issued: IssuedAccessToken | None,
) -> MaxInitAuthResponseDTO:
    """Дублирует JWT в теле ответа, если cookie в iframe (desktop) не приживается."""
    if issued is None:
        return result
    return MaxInitAuthResponseDTO(
        password_required=result.password_required,
        authenticated=result.authenticated,
        access_token=issued.token,
    )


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
    issued = await service.authenticate_with_password(payload.init_data, payload.password)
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
        raise SessionProbeDisabledException()
    name = app_settings.auth_cookie_name
    has_bearer = bool(request.headers.get("authorization", "").lower().startswith("bearer "))
    return {
        "cookie_names": list(request.cookies.keys()),
        "has_auth_cookie": name in request.cookies,
        "has_authorization_bearer": has_bearer,
        "forwarded_proto": request.headers.get("x-forwarded-proto"),
        "origin": request.headers.get("origin"),
        "referer": request.headers.get("referer"),
        "user_agent": request.headers.get("user-agent"),
    }


@router.get("/me", response_model=AuthSessionDTO, summary="Текущий пользователь")
async def auth_me(
    request: Request,
    service: FromDishka[AuthService],
    app_settings: FromDishka[Settings],
    current_user: User = CURRENT_USER_DEPENDENCY,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(AUTH_BEARER_OPTIONAL)] = None,
) -> AuthSessionDTO:
    """
    Текущая сессия: User из get_current_user (Bearer или cookie).

    Параметры:
    - **current_user** (User): пользователь из JWT.

    Возвращает:
    - **AuthSessionDTO**: роль, профиль студента при необходимости.
    """
    token = _extract_access_token(
        request,
        credentials,
        settings_auth_cookie_name=app_settings.auth_cookie_name,
    )
    if token:
        return await service.build_session_dto(current_user, token)
    return service.session_from_user(current_user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def auth_logout(
    request: Request,
    response: Response,
    service: FromDishka[AuthService],
    app_settings: FromDishka[Settings],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(AUTH_BEARER_OPTIONAL)] = None,
) -> None:
    """Отзывает JWT, сбрасывает password_verified, удаляет HttpOnly cookie."""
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
    result, issued = await service.authenticate_init_data(payload.init_data)
    if issued is not None:
        _apply_session_cookie(request, response, issued, app_settings)
    return _with_access_token(result, issued)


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
    issued = await service.authenticate_with_password(payload.init_data, payload.password)
    _apply_session_cookie(request, response, issued, app_settings)
    return _with_access_token(
        MaxInitAuthResponseDTO(password_required=False, authenticated=True),
        issued,
    )

