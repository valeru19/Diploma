from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.message_media_link import MessageMediaLink
from app.repositories.base_repository import BaseRepository
from app.repositories.sqlalchemy_result import rows_affected


class MessageMediaLinkRepository(BaseRepository[MessageMediaLink]):
    """
    Репозиторий связей Message ↔ MediaAsset.

    Только операции с таблицей message_media_links; порядок вложений — sort_order.
    """

    def __init__(self) -> None:
        super().__init__(MessageMediaLink)

    async def delete_by_message_primary_key(
        self,
        session: AsyncSession,
        message_primary_key: int,
    ) -> int:
        """
        Удаляет все связи вложений для сообщения.

        :param session: Сессия БД запроса.
        :param message_primary_key: Внутренний ключ Message.
        :return: Число удалённых строк.
        """
        stmt = delete(MessageMediaLink).where(
            MessageMediaLink.message_primary_key == message_primary_key,
        )
        result = await session.execute(stmt)
        return rows_affected(result)

    async def replace_for_message(
        self,
        session: AsyncSession,
        *,
        message_primary_key: int,
        media_asset_ids: list[int],
    ) -> None:
        """
        Атомарно перезаписывает список вложений сообщения.

        :param session: Сессия БД (flush/commit — у вызывающего сервиса).
        :param message_primary_key: Ключ Message.
        :param media_asset_ids: Упорядоченный список media_assets.primary_key.
        """
        await self.delete_by_message_primary_key(session, message_primary_key)
        for index, media_asset_id in enumerate(media_asset_ids):
            await self.create(
                session,
                message_primary_key=message_primary_key,
                media_asset_id=media_asset_id,
                sort_order=index,
            )
        await session.flush()
