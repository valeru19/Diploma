from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.certificate_type import CertificateType
from app.repositories.base_repository import BaseRepository


class CertificateTypeRepository(BaseRepository[CertificateType]):
    """Репозиторий каталога видов справок."""

    def __init__(self) -> None:
        super().__init__(CertificateType)

    async def list_active_ordered(self, session: AsyncSession) -> list[CertificateType]:
        """Возвращает активные виды справок с вариантами оформления."""
        stmt = (
            select(CertificateType)
            .where(CertificateType.is_active.is_(True))
            .options(selectinload(CertificateType.variants))
            .order_by(CertificateType.sort_order.asc(), CertificateType.primary_key.asc())
        )
        result = await session.execute(stmt)
        return list(result.scalars().all())

    async def get_by_code(
        self,
        session: AsyncSession,
        code: str,
        *,
        raise_if_not_found: bool = False,
    ) -> CertificateType | None:
        """Возвращает вид справки по стабильному коду."""
        return await self.find_by_field(session, "code", code, raise_if_not_found=raise_if_not_found)
