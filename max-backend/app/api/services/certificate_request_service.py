"""
Сервис заявок на справки: создание студентом и обработка деканатом.

Используется в `student_router` и `dean_certificate_request_router`.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dto.certificate import (
    CertificateRequestCreateDTO,
    CertificateRequestDTO,
    CertificateRequestListDTO,
)
from app.core.enums import CertificateRequestStatus
from app.core.exceptions import (
    CertificateRequestDuplicateException,
    InvalidCertificateOrderException,
    NotFoundException,
    ValidationException,
)
from app.models.certificate_request import CertificateRequest
from app.models.certificate_type import CertificateType
from app.models.student_roster import StudentRoster
from app.models.user import User
from app.repositories.certificate_request_event_repository import CertificateRequestEventRepository
from app.repositories.certificate_request_repository import CertificateRequestRepository
from app.repositories.certificate_type_repository import CertificateTypeRepository
from app.repositories.student_roster_repository import StudentRosterRepository


class CertificateRequestService:
    """
    Бизнес-логика заявок на справки.

    Создание — контур student; реестр и смена статуса — контур dean.
    """

    _ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
        CertificateRequestStatus.ACCEPTED: frozenset(
            {CertificateRequestStatus.IN_PROGRESS, CertificateRequestStatus.CANCELLED}
        ),
        CertificateRequestStatus.IN_PROGRESS: frozenset(
            {CertificateRequestStatus.READY, CertificateRequestStatus.CANCELLED}
        ),
        CertificateRequestStatus.READY: frozenset(
            {CertificateRequestStatus.ISSUED, CertificateRequestStatus.CANCELLED}
        ),
        CertificateRequestStatus.ISSUED: frozenset(),
        CertificateRequestStatus.CANCELLED: frozenset(),
    }

    def __init__(
        self,
        session: AsyncSession,
        certificate_request_repository: CertificateRequestRepository,
        certificate_request_event_repository: CertificateRequestEventRepository,
        certificate_type_repository: CertificateTypeRepository,
        student_roster_repository: StudentRosterRepository,
    ) -> None:
        self._session = session
        self._request_repository = certificate_request_repository
        self._event_repository = certificate_request_event_repository
        self._type_repository = certificate_type_repository
        self._roster_repository = student_roster_repository

    async def create_for_student(
        self,
        student_roster_pk: int,
        payload: CertificateRequestCreateDTO,
    ) -> CertificateRequestDTO:
        """
        Создаёт заявку от обучающегося.

        :param student_roster_pk: Запись контингента из JWT.
        :param payload: Параметры заказа.
        """
        roster = await self._roster_repository.get_by_id(
            self._session,
            student_roster_pk,
            raise_if_not_found=True,
        )
        cert_type = await self._type_repository.get_by_id_with_relations(
            self._session,
            payload.certificate_type_id,
            relations=["variants"],
            raise_if_not_found=True,
        )
        if cert_type is None or not cert_type.is_active:
            raise NotFoundException("Вид справки не найден")

        self._validate_order(roster, cert_type, payload)

        duplicate = await self._request_repository.has_active_duplicate(
            self._session,
            student_roster_id=student_roster_pk,
            certificate_type_id=cert_type.primary_key,
            variant_code=payload.variant_code,
            active_statuses=CertificateRequestStatus.active_statuses(),
        )
        if duplicate:
            raise CertificateRequestDuplicateException()

        request = await self._request_repository.create(
            self._session,
            student_roster_id=student_roster_pk,
            certificate_type_id=cert_type.primary_key,
            variant_code=payload.variant_code,
            language=payload.language,
            copies_count=payload.copies_count,
            status=CertificateRequestStatus.ACCEPTED,
            dean_notified_at=datetime.now(UTC),
        )
        await self._event_repository.create(
            self._session,
            certificate_request_id=request.primary_key,
            from_status=None,
            to_status=CertificateRequestStatus.ACCEPTED,
            actor_user_pk=None,
        )
        request = await self._request_repository.get_with_relations(
            self._session,
            request.primary_key,
            raise_if_not_found=True,
        )
        return self._to_dto(request)

    async def list_for_student(
        self,
        student_roster_pk: int,
        *,
        status: str | None = None,
    ) -> list[CertificateRequestDTO]:
        """Возвращает заявки текущего обучающегося; опционально — только выбранный статус."""
        requests = await self._request_repository.list_by_roster_id(
            self._session,
            student_roster_pk,
            status=status,
        )
        return [self._to_dto(item) for item in requests]

    async def list_for_dean(
        self,
        *,
        status: str | None,
        skip: int,
        limit: int,
    ) -> CertificateRequestListDTO:
        """Возвращает реестр заявок для сотрудника деканата."""
        items, total = await self._request_repository.list_for_dean(
            self._session,
            status=status,
            skip=skip,
            limit=limit,
        )
        return CertificateRequestListDTO(
            items=[self._to_dto(item) for item in items],
            total=total,
        )

    async def update_status_for_dean(
        self,
        request_primary_key: int,
        new_status: str,
        operator: User,
    ) -> CertificateRequestDTO:
        """
        Переводит заявку в новый статус от имени деканата.

        :param request_primary_key: ID заявки.
        :param new_status: Целевой статус.
        :param operator: Текущий сотрудник деканата.
        """
        request = await self._request_repository.get_with_relations(
            self._session,
            request_primary_key,
            raise_if_not_found=True,
        )
        if request is None:
            raise NotFoundException()

        allowed = self._ALLOWED_TRANSITIONS.get(request.status, frozenset())
        if new_status not in allowed:
            raise ValidationException(
                f"Переход из статуса «{request.status}» в «{new_status}» не допускается"
            )

        previous_status = request.status
        updated = await self._request_repository.update(
            self._session,
            request.primary_key,
            status=new_status,
            assigned_operator_user_pk=operator.primary_key,
        )
        if updated is None:
            raise NotFoundException()

        await self._event_repository.create(
            self._session,
            certificate_request_id=request.primary_key,
            from_status=previous_status,
            to_status=new_status,
            actor_user_pk=operator.primary_key,
        )
        refreshed = await self._request_repository.get_with_relations(
            self._session,
            request.primary_key,
            raise_if_not_found=True,
        )
        return self._to_dto(refreshed)

    def _validate_order(
        self,
        roster: StudentRoster,
        cert_type: CertificateType,
        payload: CertificateRequestCreateDTO,
    ) -> None:
        """Проверяет допустимость параметров заказа."""
        if cert_type.required_study_form and cert_type.required_study_form != roster.study_form:
            raise InvalidCertificateOrderException()

        if cert_type.requires_variant and not payload.variant_code:
            raise InvalidCertificateOrderException()

        if not cert_type.requires_variant and payload.variant_code:
            raise InvalidCertificateOrderException()

        if cert_type.requires_variant and payload.variant_code:
            valid_codes = {variant.variant_code for variant in cert_type.variants}
            if payload.variant_code not in valid_codes:
                raise InvalidCertificateOrderException()

    @staticmethod
    def _variant_title(request: CertificateRequest) -> str | None:
        if not request.variant_code:
            return None
        cert_type = request.certificate_type
        for variant in cert_type.variants:
            if variant.variant_code == request.variant_code:
                return variant.title
        return None

    @staticmethod
    def _to_dto(request: CertificateRequest) -> CertificateRequestDTO:
        """Преобразует ORM-заявку в DTO."""
        cert_type = request.certificate_type
        roster = request.student_roster
        return CertificateRequestDTO(
            primary_key=request.primary_key,
            certificate_type_id=cert_type.primary_key,
            certificate_type_code=cert_type.code,
            certificate_type_title=cert_type.full_title,
            variant_code=request.variant_code,
            variant_title=CertificateRequestService._variant_title(request),
            language=request.language,
            copies_count=request.copies_count,
            status=request.status,
            created_at=request.created_at,
            updated_at=request.updated_at,
            student_full_name=roster.full_name if roster else None,
            student_study_group=roster.study_group if roster else None,
        )
