from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dto.delivery import DeliveryCreateResultDTO, DeliveryQueueItemDTO
from app.core.exceptions import NotFoundException
from app.models.chat import Chat
from app.models.delivery_queue import DeliveryQueue
from app.repositories.chat_repository import ChatRepository
from app.repositories.delivery_queue_repository import DeliveryQueueRepository
from app.repositories.message_repository import MessageRepository


class DeliveryService:
    """Слой бизнес-логики для постановки сообщений в очередь доставки."""

    def __init__(
        self,
        session: AsyncSession,
        chat_repository: ChatRepository,
        message_repository: MessageRepository,
        delivery_queue_repository: DeliveryQueueRepository,
    ) -> None:
        # AsyncSession: транзакции и flush/commit в рамках одного HTTP-запроса.
        self._session = session
        # ChatRepository: читает/создает Chat по внешним max_chat_id.
        self._chat_repository = chat_repository
        # MessageRepository: создает Message (текст и медиа payload).
        self._message_repository = message_repository
        # DeliveryQueueRepository: управляет таблицей очереди DeliveryQueue.
        self._delivery_queue_repository = delivery_queue_repository

    async def send_now(
        self,
        message_primary_key: int,
        chat_ids: list[int],
        source: str,
    ) -> DeliveryCreateResultDTO:
        """
        Упрощенный сценарий немедленной отправки.

        Бизнес-логика эквивалентна schedule(), но scheduled_at принудительно
        выставляется в текущий UTC, чтобы задача сразу стала доступной worker-у.
        """
        return await self.schedule(
            message_primary_key=message_primary_key,
            chat_ids=chat_ids,
            source=source,
            scheduled_at=datetime.now(timezone.utc),
        )

    async def schedule(
        self,
        message_primary_key: int,
        chat_ids: list[int],
        source: str,
        scheduled_at: datetime,
    ) -> DeliveryCreateResultDTO:
        """
        Алгоритм постановки в очередь:
        1) нормализуем `scheduled_at` в timezone-aware UTC;
        2) проверяем, что Message уже существует;
        3) убеждаемся, что все chat_ids существуют в таблице Chat;
        4) создаем N записей DeliveryQueue (по одной на чат);
        5) возвращаем DTO с созданными primary key.
        """
        # datetime: должен быть timezone-aware для корректного сравнения в worker.
        normalized_scheduled_at = (
            scheduled_at if scheduled_at.tzinfo else scheduled_at.replace(tzinfo=timezone.utc)
        )

        # message_primary_key создается в /messages (MessageService.create -> INSERT в messages).
        # Здесь мы только валидируем, что такой Message уже существует.
        message = await self._message_repository.get_by_id(
            self._session,
            message_primary_key,
            raise_if_not_found=False,
        )
        if message is None:
            raise NotFoundException()

        # chats: list[Chat] в том же порядке, что входные chat_ids.
        chats = await self._ensure_chats_exist(chat_ids)
        # ВАЖНО: chat_primary_key появляется после create/create_many в таблице chats.
        # Дальше именно этот внутренний ID пишем в DeliveryQueue.chat_primary_key.
        # queue_items: list[DeliveryQueue], каждая запись связывает message и chat.
        chat_primary_keys = [chat.primary_key for chat in chats]
        existing_items = await self._delivery_queue_repository.find_many_by_conditions(
            self._session,
            {
                "message_primary_key": message_primary_key,
                "chat_primary_key": chat_primary_keys,
            },
        )
        existing_chat_pks = {item.chat_primary_key for item in existing_items}
        create_payload = [
            {
                "message_primary_key": message_primary_key,
                "chat_primary_key": chat.primary_key,
                "scheduled_at": normalized_scheduled_at,
                "status": "pending",
            }
            for chat in chats
            if chat.primary_key not in existing_chat_pks
        ]

        if create_payload:
            try:
                await self._delivery_queue_repository.create_many(self._session, create_payload)
            except IntegrityError:
                # Возможна гонка между параллельными запросами на одинаковую связку message/chat.
                await self._session.rollback()

        queue_items = await self._delivery_queue_repository.find_many_by_conditions(
            self._session,
            {
                "message_primary_key": message_primary_key,
                "chat_primary_key": chat_primary_keys,
            },
        )
        queue_item_by_chat_pk = {item.chat_primary_key: item for item in queue_items}
        ordered_queue_items = [queue_item_by_chat_pk[chat.primary_key] for chat in chats]

        return DeliveryCreateResultDTO(
            message_primary_key=message.primary_key,
            queue_item_primary_keys=[item.primary_key for item in ordered_queue_items],
            scheduled_at=normalized_scheduled_at,
            created_count=len(create_payload),
        )

    async def cancel(self, queue_item_primary_key: int) -> DeliveryQueueItemDTO:
        """
        Алгоритм отмены:
        1) читаем элемент очереди;
        2) если уже sent — оставляем без изменений;
        3) иначе переводим в cancelled;
        4) возвращаем актуальный статус.
        """
        # queue_item_primary_key: внутренний int-идентификатор записи очереди.
        queue_item = await self._delivery_queue_repository.get_by_id(
            self._session,
            queue_item_primary_key,
            raise_if_not_found=False,
        )
        if queue_item is None:
            raise NotFoundException()

        if queue_item.status != "sent":
            await self._delivery_queue_repository.update(
                self._session,
                queue_item_primary_key,
                status="cancelled",
            )

        return await self.get_status(queue_item_primary_key)

    async def get_status(self, queue_item_primary_key: int) -> DeliveryQueueItemDTO:
        """Читает элемент очереди с relations chat/message и формирует DTO статуса."""
        # relations нужны для отдачи max_chat_id и text в DTO без доп. запросов.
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
        """
        Нормализация входных chat_ids в локальные Chat:
        1) читаем уже существующие по max_chat_id;
        2) создаем недостающие;
        3) возвращаем список в исходном порядке запроса.
        """
        # max_chat_ids: внешние ID бесед MAX API, тип list[int].
        existing_chats = await self._chat_repository.find_many_by_conditions(
            self._session,
            {"max_chat_id": max_chat_ids},
        )
        # existing_by_max_id: dict[int, Chat] для O(1)-доступа по max_chat_id.
        existing_by_max_id = {chat.max_chat_id: chat for chat in existing_chats}

        # missing_ids: список ID чатов, которых пока нет в нашей БД.
        missing_ids = [chat_id for chat_id in max_chat_ids if chat_id not in existing_by_max_id]
        if missing_ids:
            # created_chats: новые ORM-объекты Chat, созданные пакетно.
            # Здесь БД генерирует Chat.primary_key для каждого нового max_chat_id.
            created_chats = await self._chat_repository.create_many(
                self._session,
                [{"max_chat_id": chat_id, "is_active": True} for chat_id in missing_ids],
            )
            for chat in created_chats:
                existing_by_max_id[chat.max_chat_id] = chat

        # Возвращаем в исходном порядке, чтобы ответ API был предсказуем.
        return [existing_by_max_id[chat_id] for chat_id in max_chat_ids]

    async def list_queue(self) -> list[DeliveryQueueItemDTO]:
        """Возвращает срез очереди доставки с данными message/chat для API-ответа."""
        queue_items = await self._delivery_queue_repository.get_all(
            self._session,
            relations=["chat", "message"],
            order_by="scheduled_at",
        )
        return [self._to_dto(item) for item in queue_items]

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
