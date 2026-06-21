from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import NotFoundException
from app.models.certificate_request import CertificateRequest
from app.models.certificate_type import CertificateType
from app.repositories.base_repository import BaseRepository


class CertificateRequestRepository(BaseRepository[CertificateRequest]):
    """Репозиторий заявок на справки."""

    def __init__(self) -> None:
        super().__init__(CertificateRequest)

    async def list_by_roster_id(
        self,
        session: AsyncSession,
        student_roster_id: int,
        *,
        status: str | None = None,
    ) -> list[CertificateRequest]:
        """Возвращает заявки обучающегося, новые сверху; опционально — фильтр по статусу."""
        stmt = (
            select(CertificateRequest)
            .where(CertificateRequest.student_roster_id == student_roster_id)
            .options(
                selectinload(CertificateRequest.certificate_type).selectinload(
                    CertificateType.variants
                ),
                selectinload(CertificateRequest.student_roster),
            )
            .order_by(CertificateRequest.created_at.desc())
        )
        if status is not None:
            stmt = stmt.where(CertificateRequest.status == status)
        result = await session.execute(stmt)
        return list(result.scalars().all())

    async def get_with_relations(
        self,
        session: AsyncSession,
        primary_key: int,
        *,
        raise_if_not_found: bool = True,
    ) -> CertificateRequest | None:
        """Возвращает заявку с типом справки и записью контингента."""
        stmt = (
            select(CertificateRequest)
            .where(CertificateRequest.primary_key == primary_key)
            .options(
                selectinload(CertificateRequest.certificate_type).selectinload(
                    CertificateType.variants
                ),
                selectinload(CertificateRequest.student_roster),
            )
        )
        result = await session.execute(stmt)
        request = result.scalar_one_or_none()
        if request is None and raise_if_not_found:
            raise NotFoundException()
        return request

    async def has_active_duplicate(
        self,
        session: AsyncSession,
        *,
        student_roster_id: int,
        certificate_type_id: int,
        variant_code: str | None,
        active_statuses: frozenset[str],
    ) -> bool:
        """Проверяет наличие незавершённой заявки того же вида."""
        stmt = select(CertificateRequest.primary_key).where(
            CertificateRequest.student_roster_id == student_roster_id,
            CertificateRequest.certificate_type_id == certificate_type_id,
            CertificateRequest.status.in_(list(active_statuses)),
        )
        if variant_code is None:
            stmt = stmt.where(CertificateRequest.variant_code.is_(None))
        else:
            stmt = stmt.where(CertificateRequest.variant_code == variant_code)

        result = await session.execute(stmt.limit(1))
        return result.scalar_one_or_none() is not None

    async def list_for_dean(
        self,
        session: AsyncSession,
        *,
        status: str | None,
        skip: int,
        limit: int,
    ) -> tuple[list[CertificateRequest], int]:
        """Возвращает реестр заявок для сотрудника деканата."""
        stmt = select(CertificateRequest).options(
            selectinload(CertificateRequest.certificate_type).selectinload(CertificateType.variants),
            selectinload(CertificateRequest.student_roster),
        )
        if status is not None:
            stmt = stmt.where(CertificateRequest.status == status)

        count_stmt = select(func.count()).select_from(stmt.subquery())
        total_count = (await session.execute(count_stmt)).scalar_one()

        stmt = (
            stmt.order_by(CertificateRequest.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await session.execute(stmt)
        return list(result.scalars().all()), total_count
