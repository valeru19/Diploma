from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import BroadcastLog
from app.repositories.interfaces import IRepository


class BroadcastRepository(IRepository[BroadcastLog]):
    """
    Репозиторий для таблицы broadcast_logs.

    Связь с общей реализацией CRUD идет через IRepository[BroadcastLog]:
    DI передает сюда BaseRepository[BroadcastLog] как реализацию интерфейса,
    а этот класс добавляет только методы, специфичные для broadcast_logs.

    Сервисный слой (BroadcastService) принимает этот класс через DI.
    При необходимости его можно заменить на MockBroadcastRepository
    в тестах — контракт IRepository гарантирует совместимость.
    """

    def __init__(self, session: AsyncSession, repository: IRepository[BroadcastLog]) -> None:
        self._session = session
        self._repository = repository

    async def get_by_id(
        self,
        session: AsyncSession,
        primary_key: int,
        raise_if_not_found: bool = True,
    ) -> BroadcastLog | None:
        return await self._repository.get_by_id(session, primary_key, raise_if_not_found)

    async def get_all(
        self,
        session: AsyncSession,
        relations: list[str] | None = None,
        order_by: str | None = None,
        order_desc: bool = False,
    ) -> list[BroadcastLog]:
        return await self._repository.get_all(session, relations, order_by, order_desc)

    async def create(self, session: AsyncSession, **kwargs) -> BroadcastLog:
        return await self._repository.create(session, **kwargs)

    async def update(self, session: AsyncSession, primary_key: int, **kwargs) -> BroadcastLog | None:
        return await self._repository.update(session, primary_key, **kwargs)

    async def delete(self, session: AsyncSession, primary_key: int) -> bool:
        return await self._repository.delete(session, primary_key)

    async def exists(self, session: AsyncSession, conditions: dict) -> bool:
        return await self._repository.exists(session, conditions)

    async def count(self, session: AsyncSession, filters: dict | None = None) -> int:
        return await self._repository.count(session, filters)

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
