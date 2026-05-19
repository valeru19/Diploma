from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.message import Message
from app.models.message_media_link import MessageMediaLink
from app.repositories.base_repository import BaseRepository

# Eager load для async: без lazy load при обращении к media_links / media_asset.
_MESSAGE_MEDIA_LOAD = (
    selectinload(Message.media_links).selectinload(MessageMediaLink.media_asset),
    selectinload(Message.media_asset),
)


class MessageRepository(BaseRepository[Message]):
    """
    Репозиторий таблицы messages.

    Специализированные методы загружают вложения через selectinload.
    """

    def __init__(self) -> None:
        super().__init__(Message)

    async def list_with_media(self, session: AsyncSession) -> list[Message]:
        """
        Возвращает все сообщения с предзагруженными вложениями.

        :param session: Сессия БД.
        """
        stmt = select(Message).options(*_MESSAGE_MEDIA_LOAD).order_by(Message.primary_key)
        result = await session.execute(stmt)
        return list(result.scalars().unique().all())

    async def get_with_media(
        self,
        session: AsyncSession,
        primary_key: int,
    ) -> Message | None:
        """
        Одно сообщение по primary_key с вложениями.

        :param session: Сессия БД.
        :param primary_key: Ключ Message.
        """
        stmt = (
            select(Message)
            .where(Message.primary_key == primary_key)
            .options(*_MESSAGE_MEDIA_LOAD)
        )
        result = await session.execute(stmt)
        return result.scalar_one_or_none()
