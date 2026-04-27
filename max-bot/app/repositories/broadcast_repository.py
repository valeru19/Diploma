from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import BroadcastLog
from app.repositories.base_repository import BaseRepository
# Явный импорт интерфейса — документирует контракт этого репозитория
from app.repositories.interfaces import IRepository


class BroadcastRepository(BaseRepository[BroadcastLog]):
    """
    Репозиторий для таблицы broadcast_logs.

    Цепочка наследования:
        IRepository[BroadcastLog]        ← контракт (interfaces.py)
            ↑
        BaseRepository[BroadcastLog]     ← реализация через SQLAlchemy
            ↑
        BroadcastRepository              ← методы, специфичные для broadcast_logs

    Сервисный слой (BroadcastService) принимает этот класс через DI.
    При необходимости его можно заменить на MockBroadcastRepository
    в тестах — контракт IRepository гарантирует совместимость.
    """

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(BroadcastLog)
        self._session = session

    async def add_log(
        self,
        initiated_by: int,
        chat_id: int,
        text: str,
        sent: int,
        failed: int,
        source: str,
    ) -> BroadcastLog:
        """Создает запись журнала после попытки отправить сообщение в MAX."""

        entity = BroadcastLog(
            initiated_by=initiated_by,
            chat_id=chat_id,
            text=text,
            sent=sent,
            failed=failed,
            source=source,
        )
        self._session.add(entity)
        await self._session.flush()
        await self._session.refresh(entity)
        return entity

    async def list_logs(self, limit: int = 50) -> list[BroadcastLog]:
        """Возвращает последние записи журнала для диагностики и будущих админ-сценариев."""

        statement = select(BroadcastLog).order_by(BroadcastLog.primary_key.desc()).limit(limit)
        rows = await self._session.execute(statement)
        return list(rows.scalars().all())
