from __future__ import annotations

from sqlalchemy import inspect as sa_inspect
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dto.message import MessageCreateRequestDTO, MessageDTO, MessageMediaItemDTO, MessageUpdateRequestDTO
from app.core.config import Settings
from app.core.exceptions import NotFoundException
from app.models.media_asset import MediaAsset
from app.models.message import Message
from app.repositories.broadcast_repository import BroadcastRepository
from app.repositories.delivery_queue_repository import DeliveryQueueRepository
from app.repositories.media_asset_repository import MediaAssetRepository
from app.repositories.message_media_link_repository import MessageMediaLinkRepository
from app.repositories.message_repository import MessageRepository
from app.repositories.user_repository import UserRepository


class InvalidAuthorException(Exception):
    """Передан author_primary_key, которого нет в users."""


class InvalidMediaAssetException(Exception):
    """Один или несколько media_asset_id не найдены в media_assets."""


class MessageDeleteForbiddenException(Exception):
    """Удалять сообщение может только автор или администратор."""


class MessageService:
    """
    Бизнес-логика каталога сообщений рассылки.

    Создание/редактирование текста и нескольких вложений (media_assets),
    проверка автора и прав на удаление. Используется в message_router.
    """

    def __init__(
        self,
        session: AsyncSession,
        message_repository: MessageRepository,
        message_media_link_repository: MessageMediaLinkRepository,
        user_repository: UserRepository,
        delivery_queue_repository: DeliveryQueueRepository,
        broadcast_repository: BroadcastRepository,
        media_asset_repository: MediaAssetRepository,
        settings: Settings,
    ) -> None:
        self._session = session
        self._message_repository = message_repository
        self._media_link_repository = message_media_link_repository
        self._user_repository = user_repository
        self._delivery_queue_repository = delivery_queue_repository
        self._broadcast_repository = broadcast_repository
        self._media_repository = media_asset_repository
        self._settings = settings

    async def create(self, payload: MessageCreateRequestDTO) -> MessageDTO:
        """
        Создаёт сообщение с текстом и/или вложениями.

        :param payload: DTO из POST /messages.
        """
        if payload.author_primary_key is not None:
            author = await self._user_repository.get_by_id(
                self._session,
                payload.author_primary_key,
                raise_if_not_found=False,
            )
            if author is None:
                raise InvalidAuthorException()

        await self._ensure_media_assets_exist(payload.media_asset_ids)

        message = await self._message_repository.create(
            self._session,
            author_primary_key=payload.author_primary_key,
            text=payload.text,
            media_asset_id=payload.media_asset_ids[0] if payload.media_asset_ids else None,
        )
        await self._replace_media_links(message.primary_key, payload.media_asset_ids)
        loaded = await self._message_repository.get_with_media(self._session, message.primary_key)
        if loaded is None:
            raise NotFoundException("Message not found")
        return self._to_dto(loaded)

    async def get(self, primary_key: int) -> MessageDTO:
        """
        Возвращает одно сообщение по id.

        :param primary_key: primary_key Message.
        """
        message = await self._message_repository.get_with_media(self._session, primary_key)
        if message is None:
            raise NotFoundException("Message not found")
        return self._to_dto(message)

    async def list(self) -> list[MessageDTO]:
        """Список всех сообщений каталога с метаданными вложений."""
        messages = await self._message_repository.list_with_media(self._session)
        return [self._to_dto(message) for message in messages]

    async def update(self, primary_key: int, payload: MessageUpdateRequestDTO) -> MessageDTO:
        """
        Частичное обновление текста и/или вложений.

        :param primary_key: Ключ сообщения.
        :param payload: PATCH-тело (media_asset_ids заменяет весь список).
        """
        message = await self._message_repository.get_with_media(self._session, primary_key)
        if message is None:
            raise NotFoundException("Message not found")

        updates = payload.model_dump(exclude_unset=True, exclude={"media_asset_ids", "media_asset_id"})
        if updates:
            updated = await self._message_repository.update(self._session, primary_key, **updates)
            if updated is None:
                raise NotFoundException("Message not found")
            message = updated

        if payload.media_asset_ids is not None:
            await self._ensure_media_assets_exist(payload.media_asset_ids)
            await self._replace_media_links(primary_key, payload.media_asset_ids)
            message.media_asset_id = payload.media_asset_ids[0] if payload.media_asset_ids else None
        elif payload.media_asset_id is not None:
            await self._ensure_media_assets_exist([payload.media_asset_id])
            await self._replace_media_links(primary_key, [payload.media_asset_id])
            message.media_asset_id = payload.media_asset_id

        media_ids = self._collect_media_ids(message)
        if not message.text.strip() and not media_ids:
            raise ValueError("Message must have text or media_asset_ids")

        loaded = await self._message_repository.get_with_media(self._session, primary_key)
        return self._to_dto(loaded or message)

    async def delete(
        self,
        primary_key: int,
        *,
        actor_user_primary_key: int,
        actor_max_user_id: int,
    ) -> None:
        """
        Удаляет сообщение и связанные записи очереди.

        :param actor_user_primary_key: users.primary_key инициатора.
        :param actor_max_user_id: MAX user id для проверки админа.
        """
        message = await self._message_repository.get_by_id(
            self._session,
            primary_key,
            raise_if_not_found=False,
        )
        if message is None:
            raise NotFoundException("Message not found")
        if not self._can_delete_message(message, actor_user_primary_key, actor_max_user_id):
            raise MessageDeleteForbiddenException()

        await self._delivery_queue_repository.delete_by_message_primary_key(
            self._session,
            primary_key,
        )
        await self._broadcast_repository.detach_message(self._session, primary_key)
        deleted = await self._message_repository.delete(self._session, primary_key)
        if not deleted:
            raise NotFoundException("Message not found")

    async def _replace_media_links(self, message_primary_key: int, media_asset_ids: list[int]) -> None:
        """
        Перезаписывает связи без lazy-load коллекции ORM (безопасно в async).

        Делегирует в MessageMediaLinkRepository + обновляет legacy media_asset_id.
        """
        await self._media_link_repository.replace_for_message(
            self._session,
            message_primary_key=message_primary_key,
            media_asset_ids=media_asset_ids,
        )
        await self._message_repository.update(
            self._session,
            message_primary_key,
            media_asset_id=media_asset_ids[0] if media_asset_ids else None,
        )

    async def _ensure_media_assets_exist(self, media_asset_ids: list[int]) -> None:
        """Проверяет, что все id вложений существуют в media_assets."""
        if not media_asset_ids:
            return
        unique_ids = list(dict.fromkeys(media_asset_ids))
        found = await self._media_repository.count_existing_ids(self._session, unique_ids)
        if found != len(unique_ids):
            raise InvalidMediaAssetException()

    def _can_delete_message(
        self,
        message: Message,
        actor_user_primary_key: int,
        actor_max_user_id: int,
    ) -> bool:
        if self._settings.is_admin_max_user_id(actor_max_user_id):
            return True
        if message.author_primary_key is None:
            return False
        return message.author_primary_key == actor_user_primary_key

    @staticmethod
    def _ordered_media_assets(message: Message) -> list[MediaAsset]:
        """
        Только уже загруженные связи (selectinload), без implicit lazy load в async.

        :param message: ORM Message после get_with_media / list_with_media.
        """
        message_state = sa_inspect(message)
        if "media_links" not in message_state.unloaded and message.media_links:
            assets: list[MediaAsset] = []
            for link in sorted(message.media_links, key=lambda item: item.sort_order):
                link_state = sa_inspect(link)
                if "media_asset" not in link_state.unloaded:
                    assets.append(link.media_asset)
            if assets:
                return assets
        if "media_asset" not in message_state.unloaded and message.media_asset is not None:
            return [message.media_asset]
        return []

    @classmethod
    def _collect_media_ids(cls, message: Message) -> list[int]:
        return [asset.primary_key for asset in cls._ordered_media_assets(message)]

    @classmethod
    def format_history_display_text(cls, message: Message | None) -> str:
        """Текст и имена вложений для истории отправки (без id и source)."""
        if message is None:
            return ""
        parts: list[str] = []
        if message.text.strip():
            parts.append(message.text.strip())
        for asset in cls._ordered_media_assets(message):
            parts.append(asset.original_filename)
        return " · ".join(parts)

    @classmethod
    def _to_dto(cls, message: Message) -> MessageDTO:
        assets = cls._ordered_media_assets(message)
        media_items = [
            MessageMediaItemDTO(
                primary_key=asset.primary_key,
                original_filename=asset.original_filename,
                mime_type=asset.mime_type,
                max_upload_type=asset.max_upload_type,
                file_size_bytes=asset.file_size_bytes,
            )
            for asset in assets
        ]
        media_ids = [item.primary_key for item in media_items]
        return MessageDTO(
            primary_key=message.primary_key,
            author_primary_key=message.author_primary_key,
            text=message.text,
            media_asset_id=media_ids[0] if media_ids else message.media_asset_id,
            media_asset_ids=media_ids,
            media_assets=media_items,
        )
