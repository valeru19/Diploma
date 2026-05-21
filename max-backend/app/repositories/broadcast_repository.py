from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.broadcast_log import BroadcastLog
from app.models.chat import Chat
from app.models.message import Message
from app.models.message_media_link import MessageMediaLink
from app.repositories.base_repository import BaseRepository
from app.repositories.sqlalchemy_result import rows_affected

BroadcastHistoryRow = tuple[BroadcastLog, Message | None, Chat | None]


class BroadcastRepository(BaseRepository[BroadcastLog]):
    """Репозиторий журнала рассылки на базе общего BaseRepository."""

    def __init__(self) -> None:
        super().__init__(BroadcastLog)

    async def detach_message(self, session: AsyncSession, message_primary_key: int) -> int:
        stmt = (
            update(BroadcastLog)
            .where(BroadcastLog.message_primary_key == message_primary_key)
            .values(message_primary_key=None)
        )
        result = await session.execute(stmt)
        return rows_affected(result)

    async def list_history_paginated(
        self,
        session: AsyncSession,
        *,
        skip: int,
        limit: int,
    ) -> tuple[list[BroadcastHistoryRow], int]:
        """Страница журнала broadcast_logs: новые записи сверху, с текстом Message и названием Chat."""
        count_stmt = select(func.count()).select_from(BroadcastLog)
        total = int((await session.execute(count_stmt)).scalar_one())

        stmt = (
            select(BroadcastLog, Message, Chat)
            .outerjoin(Message, BroadcastLog.message_primary_key == Message.primary_key)
            .outerjoin(Chat, Chat.max_chat_id == BroadcastLog.chat_id)
            .options(
                selectinload(Message.media_links).selectinload(MessageMediaLink.media_asset),
                selectinload(Message.media_asset),
            )
            .order_by(BroadcastLog.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await session.execute(stmt)
        rows = [(row[0], row[1], row[2]) for row in result.all()]
        return rows, total
