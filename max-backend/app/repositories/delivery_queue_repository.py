from sqlalchemy.ext.asyncio import AsyncSession

from app.models.delivery_queue import DeliveryQueue
from app.repositories.base_repository import BaseRepository


class DeliveryQueueRepository(BaseRepository[DeliveryQueue]):
    """Репозиторий очереди доставки на базе общего BaseRepository."""

    def __init__(self) -> None:
        super().__init__(DeliveryQueue)

    async def get_queue_items_paginated(
        self,
        session: AsyncSession,
        skip: int,
        limit: int,
    ) -> tuple[list[DeliveryQueue], int]:
        """
        Возвращает страницу записей очереди с подсчётом общего числа строк.

        :param session: Асинхронная сессия SQLAlchemy.
        :param skip: Число пропускаемых записей (offset).
        :param limit: Максимум записей на странице.
        """
        return await self.get_paginated(
            session,
            skip=skip,
            limit=limit,
            order_by="scheduled_at",
            relations=["chat", "message"],
        )
