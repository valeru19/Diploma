"""
Роуты входа обучающегося (POST /auth/max/student).
"""

from __future__ import annotations

from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, Request, Response, status

from app.api.dto.student_auth import StudentLoginRequestDTO, StudentLoginResponseDTO
from app.api.rate_limiter import limiter, settings
from app.api.services.student_auth_service import StudentAuthService
from app.core.auth_cookies import set_auth_cookie
from app.core.config import Settings
from app.core.jwt_token_service import IssuedAccessToken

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
    """Устанавливает HttpOnly cookie с JWT студента."""
    set_auth_cookie(response, issued.token, issued.expires_at, app_settings, request)


@router.post("/student", response_model=StudentLoginResponseDTO, status_code=status.HTTP_200_OK)
@limiter.limit(settings.auth_password_ip_rate_limit)
async def auth_student(
    request: Request,
    response: Response,
    payload: StudentLoginRequestDTO,
    service: FromDishka[StudentAuthService],
    app_settings: FromDishka[Settings],
) -> StudentLoginResponseDTO:
    """
    Вход обучающегося: initData MAX + ID зачётной книжки + ФИО.

    Параметры:
    - **payload** (StudentLoginRequestDTO): init_data, external_student_id, full_name.

    Возвращает:
    - **StudentLoginResponseDTO**: профиль и признак успешной авторизации.
    """
    result, issued = await service.authenticate_student(
        payload.init_data,
        payload.external_student_id,
        payload.full_name,
    )
    _apply_session_cookie(request, response, issued, app_settings)
    return StudentLoginResponseDTO(
        authenticated=True,
        access_token=issued.token,
        full_name=result.full_name,
        study_group=result.study_group,
        student_roster_pk=result.student_roster_pk,
    )
