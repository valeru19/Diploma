from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.certificate_request_event import CertificateRequestEvent
from app.repositories.base_repository import BaseRepository


class CertificateRequestEventRepository(BaseRepository[CertificateRequestEvent]):
    """Репозиторий журнала смен статусов заявок."""

    def __init__(self) -> None:
        super().__init__(CertificateRequestEvent)

    async def list_by_request_id(
        self,
        session: AsyncSession,
        certificate_request_id: int,
    ) -> list[CertificateRequestEvent]:
        """Возвращает события заявки в хронологическом порядке."""
        stmt = (
            select(CertificateRequestEvent)
            .where(CertificateRequestEvent.certificate_request_id == certificate_request_id)
            .order_by(CertificateRequestEvent.primary_key.asc())
        )
        result = await session.execute(stmt)
        return list(result.scalars().all())
