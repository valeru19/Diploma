from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import BroadcastLog


class BroadcastRepository:
    """
    Repository-нода PostgreSQL.

    Репозиторий является границей между use-case и ORM. Сервис передает сюда
    уже готовые значения результата отправки, а детали SQLAlchemy-сессии и
    commit/refresh остаются внутри этого класса.
    """

    def __init__(self, session: AsyncSession) -> None:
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
        await self._session.commit()
        await self._session.refresh(entity)
        return entity

    async def list_logs(self, limit: int = 50) -> list[BroadcastLog]:
        """Возвращает последние записи журнала для диагностики и будущих админ-сценариев."""

        statement = select(BroadcastLog).order_by(BroadcastLog.id.desc()).limit(limit)
        rows = await self._session.execute(statement)
        return list(rows.scalars().all())
