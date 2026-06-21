"""
API контура обучающегося: профиль, справочник, каталог и заявки на справки.
"""

from __future__ import annotations

from typing import Annotated

from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, Query, Request, status

from app.api.dependencies.roles import STUDENT_SESSION_DEPENDENCY, StudentSessionContext
from app.api.dto.certificate import CertificateRequestCreateDTO, CertificateRequestDTO
from app.api.dto.certificate import CertificateTypeDTO
from app.api.dto.student import StudentInfoBlockDTO, StudentProfileDTO
from app.api.rate_limiter import limiter, settings
from app.api.services.certificate_catalog_service import CertificateCatalogService
from app.api.services.certificate_request_service import CertificateRequestService
from app.api.services.student_info_service import StudentInfoService

router = APIRouter(
    prefix="/student",
    tags=["student"],
    route_class=DishkaRoute,
)


@router.get("/me", response_model=StudentProfileDTO)
@limiter.limit(settings.api_rate_limit_read)
async def get_student_profile(
    request: Request,
    service: FromDishka[StudentInfoService],
    session_ctx: Annotated[StudentSessionContext, STUDENT_SESSION_DEPENDENCY],
) -> StudentProfileDTO:
    """
    Профиль обучающегося после входа.

    Параметры:
    - **session_ctx** (StudentSessionContext): JWT student + roster pk.

    Возвращает:
    - **StudentProfileDTO**: ФИО, группа, форма обучения.
    """
    _ = request
    return await service.get_profile(session_ctx.student_roster_pk)


@router.get("/info-blocks", response_model=list[StudentInfoBlockDTO])
@limiter.limit(settings.api_rate_limit_read)
async def list_student_info_blocks(
    request: Request,
    service: FromDishka[StudentInfoService],
) -> list[StudentInfoBlockDTO]:
    """
    Справочная информация для обучающегося.

    Возвращает:
    - **list[StudentInfoBlockDTO]**: опубликованные блоки.
    """
    _ = request
    return await service.list_info_blocks()


@router.get("/certificate-types", response_model=list[CertificateTypeDTO])
@limiter.limit(settings.api_rate_limit_read)
async def list_certificate_types(
    request: Request,
    service: FromDishka[CertificateCatalogService],
    session_ctx: Annotated[StudentSessionContext, STUDENT_SESSION_DEPENDENCY],
) -> list[CertificateTypeDTO]:
    """
    Каталог видов справок с учётом формы обучения.

    Возвращает:
    - **list[CertificateTypeDTO]**: доступные виды и варианты.
    """
    _ = request
    return await service.list_for_student(session_ctx.student_roster_pk)


@router.get("/certificate-requests", response_model=list[CertificateRequestDTO])
@limiter.limit(settings.api_rate_limit_read)
async def list_my_certificate_requests(
    request: Request,
    service: FromDishka[CertificateRequestService],
    session_ctx: Annotated[StudentSessionContext, STUDENT_SESSION_DEPENDENCY],
    status_filter: Annotated[str | None, Query(alias="status")] = None,
) -> list[CertificateRequestDTO]:
    """
    Заявки текущего обучающегося.

    Параметры:
    - **status** (str | None): необязательный фильтр по статусу (например `ready` для бейджа в шапке).

    Возвращает:
    - **list[CertificateRequestDTO]**: история заказов.
    """
    _ = request
    return await service.list_for_student(session_ctx.student_roster_pk, status=status_filter)


@router.post(
    "/certificate-requests",
    response_model=CertificateRequestDTO,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit(settings.api_rate_limit_write)
async def create_certificate_request(
    request: Request,
    payload: CertificateRequestCreateDTO,
    service: FromDishka[CertificateRequestService],
    session_ctx: Annotated[StudentSessionContext, STUDENT_SESSION_DEPENDENCY],
) -> CertificateRequestDTO:
    """
    Создание заявки на справку.

    Параметры:
    - **payload** (CertificateRequestCreateDTO): вид, вариант, язык, число экземпляров.

    Возвращает:
    - **CertificateRequestDTO**: созданная заявка.
    """
    _ = request
    return await service.create_for_student(session_ctx.student_roster_pk, payload)
