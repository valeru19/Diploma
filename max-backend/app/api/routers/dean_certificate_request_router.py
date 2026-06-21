"""
API реестра заявок на справки для сотрудника деканата.
"""

from __future__ import annotations

from typing import Annotated

from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, Query, Request, status

from app.api.dependencies.roles import DEAN_USER_DEPENDENCY
from app.api.dto.certificate import (
    CertificateRequestDTO,
    CertificateRequestListDTO,
    CertificateRequestStatusUpdateDTO,
)
from app.api.rate_limiter import limiter, settings
from app.api.services.certificate_request_service import CertificateRequestService
from app.models.user import User

router = APIRouter(
    prefix="/certificate-requests",
    tags=["certificate-requests"],
    route_class=DishkaRoute,
)


@router.get("", response_model=CertificateRequestListDTO)
@limiter.limit(settings.api_rate_limit_read)
async def list_certificate_requests(
    request: Request,
    service: FromDishka[CertificateRequestService],
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> CertificateRequestListDTO:
    """
    Реестр заявок на справки для деканата.

    Параметры:
    - **status** (str | None): фильтр по статусу.
    - **skip** (int): пропуск записей.
    - **limit** (int): размер страницы.

    Возвращает:
    - **CertificateRequestListDTO**: список и total.
    """
    _ = request
    return await service.list_for_dean(status=status_filter, skip=skip, limit=limit)


@router.patch("/{request_primary_key}", response_model=CertificateRequestDTO)
@limiter.limit(settings.api_rate_limit_write)
async def update_certificate_request_status(
    request: Request,
    request_primary_key: int,
    payload: CertificateRequestStatusUpdateDTO,
    service: FromDishka[CertificateRequestService],
    current_user: User = DEAN_USER_DEPENDENCY,
) -> CertificateRequestDTO:
    """
    Смена статуса заявки сотрудником деканата.

    Параметры:
    - **request_primary_key** (int): ID заявки.
    - **payload** (CertificateRequestStatusUpdateDTO): новый status.

    Возвращает:
    - **CertificateRequestDTO**: обновлённая заявка.
    """
    _ = request
    return await service.update_status_for_dean(
        request_primary_key,
        payload.status,
        current_user,
    )
