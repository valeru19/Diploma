from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.broadcast_log import BroadcastLog
from app.repositories.base_repository import BaseRepository
from app.repositories.sqlalchemy_result import rows_affected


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
