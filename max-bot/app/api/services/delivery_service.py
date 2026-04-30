from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dto.delivery import DeliveryCreateResultDTO, DeliveryQueueItemDTO
from app.core.exceptions import NotFoundException
from app.models.chat import Chat
from app.models.delivery_queue import DeliveryQueue
from app.repositories.chat_repository import ChatRepository
from app.repositories.delivery_queue_repository import DeliveryQueueRepository
from app.repositories.message_repository import MessageRepository


class DeliveryService:
    """Сервис API-управления отложенной и немедленной отправкой."""

    def __init__(
        self,
        session: AsyncSession,
        chat_repository: ChatRepository,
        message_repository: MessageRepository,
        delivery_queue_repository: DeliveryQueueRepository,
    ) -> None:
        self._session = session
        self._chat_repository = chat_repository
        self._message_repository = message_repository
        self._delivery_queue_repository = delivery_queue_repository

    async def send_now(
        self,
        text: str,
        chat_ids: list[int],
        author_primary_key: int | None,
        media_payload: dict | None,
        source: str,
    ) -> DeliveryCreateResultDTO:
        return await self.schedule(
            text=text,
            chat_ids=chat_ids,
            author_primary_key=author_primary_key,
            media_payload=media_payload,
            source=source,
            scheduled_at=datetime.now(timezone.utc),
        )

    async def schedule(
        self,
        text: str,
        chat_ids: list[int],
        author_primary_key: int | None,
        media_payload: dict | None,
        source: str,
        scheduled_at: datetime,
    ) -> DeliveryCreateResultDTO:
        normalized_scheduled_at = (
            scheduled_at if scheduled_at.tzinfo else scheduled_at.replace(tzinfo=timezone.utc)
        )

        message = await self._message_repository.create(
            self._session,
            author_primary_key=author_primary_key,
            text=text,
            media_payload=media_payload,
        )

        chats = await self._ensure_chats_exist(chat_ids)
        queue_items = await self._delivery_queue_repository.create_many(
            self._session,
            [
                {
                    "message_primary_key": message.primary_key,
                    "chat_primary_key": chat.primary_key,
                    "scheduled_at": normalized_scheduled_at,
                    "status": "pending",
                }
                for chat in chats
            ],
        )

        return DeliveryCreateResultDTO(
            message_primary_key=message.primary_key,
            queue_item_primary_keys=[item.primary_key for item in queue_items],
            scheduled_at=normalized_scheduled_at,
            created_count=len(queue_items),
        )

    async def cancel(self, queue_item_primary_key: int) -> DeliveryQueueItemDTO:
        queue_item = await self._delivery_queue_repository.get_by_id(
            self._session,
            queue_item_primary_key,
            raise_if_not_found=False,
        )
        if queue_item is None:
            raise NotFoundException()

        if queue_item.status != "sent":
            queue_item = await self._delivery_queue_repository.update(
                self._session,
                queue_item_primary_key,
                status="cancelled",
            )

        return await self.get_status(queue_item_primary_key)

    async def get_status(self, queue_item_primary_key: int) -> DeliveryQueueItemDTO:
        queue_item = await self._delivery_queue_repository.get_by_id_with_relations(
            self._session,
            queue_item_primary_key,
            relations=["chat", "message"],
            raise_if_not_found=False,
        )
        if queue_item is None:
            raise NotFoundException()
        return self._to_dto(queue_item)

    async def _ensure_chats_exist(self, max_chat_ids: list[int]) -> list[Chat]:
        existing_chats = await self._chat_repository.find_many_by_conditions(
            self._session,
            {"max_chat_id": max_chat_ids},
        )
        existing_by_max_id = {chat.max_chat_id: chat for chat in existing_chats}

        missing_ids = [chat_id for chat_id in max_chat_ids if chat_id not in existing_by_max_id]
        if missing_ids:
            created_chats = await self._chat_repository.create_many(
                self._session,
                [{"max_chat_id": chat_id, "is_active": True} for chat_id in missing_ids],
            )
            for chat in created_chats:
                existing_by_max_id[chat.max_chat_id] = chat

        return [existing_by_max_id[chat_id] for chat_id in max_chat_ids]

    @staticmethod
    def _to_dto(queue_item: DeliveryQueue) -> DeliveryQueueItemDTO:
        return DeliveryQueueItemDTO(
            primary_key=queue_item.primary_key,
            message_primary_key=queue_item.message_primary_key,
            chat_primary_key=queue_item.chat_primary_key,
            max_chat_id=queue_item.chat.max_chat_id,
            text=queue_item.message.text,
            scheduled_at=queue_item.scheduled_at,
            delivered_at=queue_item.delivered_at,
            status=queue_item.status,
            attempts=queue_item.attempts,
            last_error=queue_item.last_error,
        )
