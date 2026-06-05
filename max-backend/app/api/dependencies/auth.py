"""
Зависимости авторизации FastAPI.

- AUTH_BEARER / AUTH_CREDENTIALS_DEPENDENCY — строгий Bearer (Swagger, API-клиенты).
- get_current_user — мост Depends → dishka → AuthService; токен из cookie (mini app) или Bearer.
"""

from __future__ import annotations

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.api.services.auth_service import AuthService
from app.core.config import Settings
from app.models.user import User

# Извлекает Bearer из Authorization; без заголовка — 403 (кнопка Authorize в Swagger).
AUTH_BEARER = HTTPBearer()

# Cookie может заменить заголовок — для MAX mini app (withCredentials).
AUTH_BEARER_OPTIONAL = HTTPBearer(auto_error=False)

AUTH_CREDENTIALS_DEPENDENCY = Depends(AUTH_BEARER)


def _extract_access_token(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None,
    *,
    settings_auth_cookie_name: str,
) -> str | None:
    """
    Bearer из заголовка — приоритетнее cookie.

    В desktop MAX (iframe web.max.ru) cookie часто не сохраняется или остаётся
    устаревшая после logout; фронт кладёт свежий JWT в Authorization после init/password.
  """
    if credentials is not None and credentials.credentials:
        return credentials.credentials
    cookie_token = request.cookies.get(settings_auth_cookie_name)
    if cookie_token:
        return cookie_token
    return None


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(AUTH_BEARER_OPTIONAL),
) -> User:
    """
    Точка входа авторизации: JWT → ORM User.

    AuthService берётся из request.state.dishka_container (request-scope), не через прямой import.
    """
    container = request.state.dishka_container
    auth_service = await container.get(AuthService)
    settings = await container.get(Settings)
    token = _extract_access_token(
        request,
        credentials,
        settings_auth_cookie_name=settings.auth_cookie_name,
    )
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Требуется авторизация",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return await auth_service.get_current_user(token)
