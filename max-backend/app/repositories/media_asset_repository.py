from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.media_asset import MediaAsset
from app.repositories.base_repository import BaseRepository


class MediaAssetRepository(BaseRepository[MediaAsset]):
    """Репозиторий загруженных медиафайлов (таблица media_assets)."""

    def __init__(self) -> None:
        super().__init__(MediaAsset)

    async def count_existing_ids(
        self,
        session: AsyncSession,
        media_asset_ids: list[int],
    ) -> int:
        """
        Считает, сколько из переданных id реально есть в БД.

        :param session: Сессия БД.
        :param media_asset_ids: Список primary_key для проверки.
        """
        if not media_asset_ids:
            return 0
        stmt = select(func.count()).select_from(MediaAsset).where(
            MediaAsset.primary_key.in_(media_asset_ids),
        )
        result = await session.execute(stmt)
        return int(result.scalar_one())
