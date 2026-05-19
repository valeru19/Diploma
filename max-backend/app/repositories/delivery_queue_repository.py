"""
Очередь доставки в PostgreSQL.

claim_due_pending_for_dispatch — атомарный захват due-задач (FOR UPDATE SKIP LOCKED)
для безопасной работы нескольких beat/worker без двойной отправки.
"""

from datetime import datetime
from typing import Literal

from sqlalchemy import delete, func, nulls_last, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.delivery_queue import DeliveryQueue
from app.repositories.base_repository import BaseRepository
from app.repositories.sqlalchemy_result import rows_affected

QUEUE_STATUSES = ("pending", "queued", "processing", "retrying")
HISTORY_STATUSES = ("sent", "cancelled", "failed")
DeliveryListScope = Literal["queue", "history"]


class DeliveryQueueRepository(BaseRepository[DeliveryQueue]):
    """Репозиторий очереди доставки на базе общего BaseRepository."""

    def __init__(self) -> None:
        super().__init__(DeliveryQueue)

    async def delete_by_message_primary_key(self, session: AsyncSession, message_primary_key: int) -> int:
        stmt = delete(DeliveryQueue).where(DeliveryQueue.message_primary_key == message_primary_key)
        result = await session.execute(stmt)
        return rows_affected(result)

    async def delete_by_chat_primary_key(self, session: AsyncSession, chat_primary_key: int) -> int:
        stmt = delete(DeliveryQueue).where(DeliveryQueue.chat_primary_key == chat_primary_key)
        result = await session.execute(stmt)
        return rows_affected(result)

    async def get_items_paginated(
        self,
        session: AsyncSession,
        *,
        skip: int,
        limit: int,
        scope: DeliveryListScope,
    ) -> tuple[list[DeliveryQueue], int]:
        """
        queue: активные задачи, сортировка по scheduled_at (ближайшие сверху).
        history: завершённые, по времени доставки (новые сверху).
        """
        statuses = QUEUE_STATUSES if scope == "queue" else HISTORY_STATUSES
        stmt = (
            select(DeliveryQueue)
            .where(DeliveryQueue.status.in_(statuses))
            .options(selectinload(DeliveryQueue.chat), selectinload(DeliveryQueue.message))
        )
        count_stmt = select(func.count()).select_from(
            select(DeliveryQueue.primary_key).where(DeliveryQueue.status.in_(statuses)).subquery()
        )
        count_result = await session.execute(count_stmt)
        total = count_result.scalar_one()

        if scope == "queue":
            stmt = stmt.order_by(DeliveryQueue.scheduled_at.asc())
        else:
            stmt = stmt.order_by(
                nulls_last(DeliveryQueue.delivered_at.desc()),
                DeliveryQueue.scheduled_at.desc(),
            )

        stmt = stmt.offset(skip).limit(limit)
        result = await session.execute(stmt)
        return list(result.scalars().all()), total

    async def claim_due_pending_for_dispatch(
        self,
        session: AsyncSession,
        *,
        scheduled_before: datetime,
        limit: int,
    ) -> list[DeliveryQueue]:
        """
        Атомарно захватывает due-записи для диспетчера (PostgreSQL).

        В одной транзакции:
        1) SELECT … WHERE status='pending' AND scheduled_at <= :before
           ORDER BY scheduled_at LIMIT :n
           FOR UPDATE SKIP LOCKED — строки блокируются только у этого сеанса;
           занятые другим beat/worker пропускаются без ожидания.
        2) status := 'queued' для захваченных строк.

        Коммит выполняет вызывающий код (tasks.py), после чего блокировки снимаются.
        Другие инстансы диспетчера не увидят уже переведённые в queued строки.

        Требует PostgreSQL (SKIP LOCKED). Таблица delivery_queues — реляционная очередь.
        """
        stmt = (
            select(DeliveryQueue)
            .where(
                DeliveryQueue.status == "pending",
                DeliveryQueue.scheduled_at <= scheduled_before,
            )
            .order_by(DeliveryQueue.scheduled_at.asc())
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
        result = await session.execute(stmt)
        claimed = list(result.scalars().all())

        for item in claimed:
            item.status = "queued"

        if claimed:
            await session.flush()

        return claimed
