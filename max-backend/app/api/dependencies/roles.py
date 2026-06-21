"""
Зависимости разграничения ролей JWT: деканат и обучающийся.
"""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials

from app.api.dependencies.auth import AUTH_BEARER_OPTIONAL, _extract_access_token
from app.api.services.auth_service import AuthService, UserNotActiveException
from app.core.config import Settings
from app.core.enums import UserRole
from app.core.jwt_token_service import JwtTokenError, JwtTokenService
from app.models.user import User


@dataclass(frozen=True, slots=True)
class StudentSessionContext:
    """Контекст авторизованного обучающегося."""

    user: User
    student_roster_pk: int


async def _extract_token(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None,
) -> str:
    """Достаёт JWT из Bearer или HttpOnly cookie."""
    container = request.state.dishka_container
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
    return token


async def _decode_role(request: Request, token: str) -> tuple[str, int | None]:
    """Возвращает role и student_roster_pk из JWT."""
    container = request.state.dishka_container
    jwt_service = await container.get(JwtTokenService)
    try:
        payload = jwt_service.decode_access_token(token)
    except JwtTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Недействительный или просроченный токен",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    role = str(payload.get("role", UserRole.DEAN_OPERATOR))
    roster_pk = payload.get("student_roster_pk")
    roster_pk_value = int(roster_pk) if isinstance(roster_pk, int) else None
    return role, roster_pk_value


async def get_current_dean_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(AUTH_BEARER_OPTIONAL),
) -> User:
    """Текущий пользователь контура деканата (не student)."""
    token = await _extract_token(request, credentials)
    role, _ = await _decode_role(request, token)
    if role == UserRole.STUDENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Доступ только для сотрудника деканата",
        )
    container = request.state.dishka_container
    auth_service = await container.get(AuthService)
    try:
        return await auth_service.get_current_user(token)
    except UserNotActiveException as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Требуется подтверждение пароля деканата",
        ) from exc


async def get_current_student_session(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(AUTH_BEARER_OPTIONAL),
) -> StudentSessionContext:
    """Текущая сессия обучающегося с привязкой к student_roster."""
    token = await _extract_token(request, credentials)
    role, roster_pk = await _decode_role(request, token)
    if role != UserRole.STUDENT or roster_pk is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Доступ только для обучающегося",
        )
    container = request.state.dishka_container
    auth_service = await container.get(AuthService)
    user = await auth_service.get_current_user(token)
    return StudentSessionContext(user=user, student_roster_pk=roster_pk)


DEAN_USER_DEPENDENCY = Depends(get_current_dean_user)
STUDENT_SESSION_DEPENDENCY = Depends(get_current_student_session)
DEAN_REQUIRED = [Depends(get_current_dean_user)]
STUDENT_REQUIRED = [Depends(get_current_student_session)]
