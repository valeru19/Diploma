from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dto.delivery import (
    DeliveryCreateResultDTO,
    DeliveryQueueItemDTO,
    DeliveryQueuePageDTO,
)
from app.core.config import Settings, get_settings
from app.core.exceptions import NotFoundException, ValidationException
from app.models.chat import Chat
from app.models.delivery_queue import DeliveryQueue
from app.models.broadcast_log import BroadcastLog
from app.models.chat import Chat
from app.models.message import Message
from app.repositories.broadcast_repository import BroadcastRepository
from app.repositories.chat_repository import ChatRepository
from app.repositories.delivery_queue_repository import DeliveryListScope, DeliveryQueueRepository
from app.api.services.message_service import MessageService
from app.repositories.message_repository import MessageRepository


class DeliveryService:
    """
    Сервис постановки сообщений в очередь доставки и мониторинга её состояния.

    Нужен для сценариев «отправить сейчас / запланировать / отменить / посмотреть статус»
    без прямого доступа к таблицам из HTTP-слоя.

    Используется в `app.api.routers.delivery_router` и может вызываться другими сервисами
    при расширении сценариев рассылки.
    """

    def __init__(
        self,
        session: AsyncSession,
        chat_repository: ChatRepository,
        message_repository: MessageRepository,
        delivery_queue_repository: DeliveryQueueRepository,
        broadcast_repository: BroadcastRepository,
        settings: Settings | None = None,
    ) -> None:
        # ***session: транзакции и flush/commit в рамках одного HTTP-запроса.***
        self._session = session
        # ***chat_repository: читает/создаёт Chat по внешним max_chat_id.***
        self._chat_repository = chat_repository
        # ***message_repository: доступ к Message для проверки существования.***
        self._message_repository = message_repository
        # ***delivery_queue_repository: операции с таблицей DeliveryQueue.***
        self._delivery_queue_repository = delivery_queue_repository
        # ***broadcast_repository: журнал фактических попыток отправки (BroadcastLog).***
        self._broadcast_repository = broadcast_repository
        self._settings = settings or get_settings()

    async def create_immediate_deliveries(
        self,
        message_primary_key: int,
        chat_ids: list[int],
        source: str,
    ) -> DeliveryCreateResultDTO:
        """
        Ставит сообщение в очередь на немедленную отправку (время планирования — текущий UTC).

        :param message_primary_key: Внутренний ключ уже созданной Message.
        :param chat_ids: Внешние идентификаторы чатов MAX.
        :param source: Метка источника постановки в очередь.
        """
        return await self.schedule(
            message_primary_key=message_primary_key,
            chat_ids=chat_ids,
            source=source,
            scheduled_at=datetime.now(timezone.utc),
        )

    async def create_scheduled_deliveries(
        self,
        message_primary_key: int,
        chat_ids: list[int],
        source: str,
        scheduled_at: datetime | None,
    ) -> DeliveryCreateResultDTO:
        """
        Ставит сообщение в очередь на указанное будущее время (с валидацией времени).

        :param message_primary_key: Внутренний ключ уже созданной Message.
        :param chat_ids: Внешние идентификаторы чатов MAX.
        :param source: Метка источника постановки в очередь.
        :param scheduled_at: Плановое время отправки; обязательно и должно быть в будущем.
        """
        if scheduled_at is None:
            raise ValidationException("Поле scheduled_at обязательно для отложенной доставки.")

        if len(chat_ids) > 100:
            raise ValidationException("Слишком много chat_ids за один запрос.")

        normalized = scheduled_at if scheduled_at.tzinfo else scheduled_at.replace(tzinfo=timezone.utc)
        min_future = datetime.now(timezone.utc).timestamp() + self._settings.delivery_schedule_min_future_seconds
        if normalized.timestamp() < min_future:
            raise ValidationException("Время scheduled_at должно быть в будущем.")

        return await self.schedule(
            message_primary_key=message_primary_key,
            chat_ids=chat_ids,
            source=source,
            scheduled_at=normalized,
        )

    async def schedule(
        self,
        message_primary_key: int,
        chat_ids: list[int],
        source: str,
        scheduled_at: datetime,
    ) -> DeliveryCreateResultDTO:
        """
        Формирует записи очереди доставки: проверяет Message, резолвит чаты, создаёт или обновляет строки.

        Для пары (message, chat) в БД не больше одной строки (уникальный ключ). Если запись уже есть:
        при статусе «pending» обновляется только `scheduled_at`; при «sent» / «failed» / «cancelled»
        строка сбрасывается в «pending» с новым временем; при «queued» / «processing» — ошибка валидации.

        :param message_primary_key: Внутренний ключ Message.
        :param chat_ids: Внешние идентификаторы чатов MAX.
        :param source: Метка источника (для аудита; не пишется в БД в текущей схеме).
        :param scheduled_at: Плановое время (должно быть timezone-aware; иначе нормализуется в UTC).
        """
        _ = source
        normalized_scheduled_at = (
            scheduled_at if scheduled_at.tzinfo else scheduled_at.replace(tzinfo=timezone.utc)
        )

        message = await self._message_repository.get_by_id(
            self._session,
            message_primary_key,
            raise_if_not_found=False,
        )
        if message is None:
            raise NotFoundException("Сообщение не найдено")

        chats = await self._ensure_chats_exist(chat_ids)
        chat_primary_keys = [chat.primary_key for chat in chats]

        created_count = 0
        updated_count = 0

        for chat in chats:
            existing = await self._delivery_queue_repository.find_by_conditions(
                self._session,
                {
                    "message_primary_key": message_primary_key,
                    "chat_primary_key": chat.primary_key,
                },
                raise_if_not_found=False,
            )
            if existing is None:
                await self._delivery_queue_repository.create(
                    self._session,
                    message_primary_key=message_primary_key,
                    chat_primary_key=chat.primary_key,
                    scheduled_at=normalized_scheduled_at,
                    status="pending",
                )
                created_count += 1
                continue

            if existing.status in ("queued", "processing"):
                raise ValidationException(
                    f"Сообщение #{message_primary_key} в чат max_chat_id={chat.max_chat_id} "
                    f"уже в обработке (задача #{existing.primary_key}, статус «{existing.status}»). "
                    "Дождитесь отправки или отмените задачу."
                )

            if existing.status not in ("pending", "sent", "failed", "cancelled"):
                raise ValidationException(f"Неизвестный статус очереди: {existing.status}")

            row = await self._session.get(DeliveryQueue, existing.primary_key)
            if row is None:
                raise NotFoundException("Элемент очереди не найден")

            if existing.status == "pending":
                row.scheduled_at = normalized_scheduled_at
            else:
                row.status = "pending"
                row.scheduled_at = normalized_scheduled_at
                row.delivered_at = None
                row.attempts = 0
                row.last_error = None

            await self._session.flush()
            updated_count += 1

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
            created_count=created_count,
            updated_count=updated_count,
        )

    async def cancel_delivery_queue_item(self, queue_item_primary_key: int) -> DeliveryQueueItemDTO:
        """
        Отменяет элемент очереди, если отправка ещё не завершена (статус не sent).

        :param queue_item_primary_key: Внутренний ключ строки DeliveryQueue.
        """
        queue_item = await self._delivery_queue_repository.get_by_id(
            self._session,
            queue_item_primary_key,
            raise_if_not_found=False,
        )
        if queue_item is None:
            raise NotFoundException("Элемент очереди не найден")

        if queue_item.status != "sent":
            await self._delivery_queue_repository.update(
                self._session,
                queue_item_primary_key,
                status="cancelled",
            )

        return await self.get_delivery_queue_item(queue_item_primary_key)

    async def get_delivery_queue_item(self, queue_item_primary_key: int) -> DeliveryQueueItemDTO:
        """
        Возвращает актуальное состояние одного элемента очереди с данными чата и сообщения.

        :param queue_item_primary_key: Внутренний ключ строки DeliveryQueue.
        """
        queue_item = await self._delivery_queue_repository.get_by_id_with_relations(
            self._session,
            queue_item_primary_key,
            relations=["chat", "message"],
            raise_if_not_found=False,
        )
        if queue_item is None:
            raise NotFoundException("Элемент очереди не найден")
        return self._to_dto(queue_item)

    async def list_delivery_queue_page(
        self,
        skip: int,
        limit: int,
        *,
        scope: DeliveryListScope = "queue",
    ) -> DeliveryQueuePageDTO:
        """
        queue — активные задачи (ближайшая отправка сверху).
        history — журнал из broadcast_logs (успешные и неудачные попытки, новые сверху).
        """
        if scope == "history":
            rows, total = await self._broadcast_repository.list_history_paginated(
                self._session,
                skip=skip,
                limit=limit,
            )
            return DeliveryQueuePageDTO(
                items=[self._broadcast_log_to_dto(log, message, chat) for log, message, chat in rows],
                total=total,
            )

        queue_items, total = await self._delivery_queue_repository.get_items_paginated(
            self._session,
            skip=skip,
            limit=limit,
            scope=scope,
        )
        return DeliveryQueuePageDTO(
            items=[self._to_dto(item) for item in queue_items],
            total=total,
        )

    async def _ensure_chats_exist(self, max_chat_ids: list[int]) -> list[Chat]:
        """
        Проверяет, что все max_chat_id существуют в локальном каталоге chats и включены.

        :param max_chat_ids: Список внешних идентификаторов чатов в порядке запроса.
        """
        existing_chats = await self._chat_repository.find_many_by_conditions(
            self._session,
            {"max_chat_id": max_chat_ids},
        )
        existing_by_max_id = {chat.max_chat_id: chat for chat in existing_chats}

        missing_ids = [chat_id for chat_id in max_chat_ids if chat_id not in existing_by_max_id]
        if missing_ids:
            missing_list = ", ".join(str(chat_id) for chat_id in missing_ids[:10])
            suffix = "" if len(missing_ids) <= 10 else f" и еще {len(missing_ids) - 10}"
            raise ValidationException(
                "Нельзя отправлять в беседы вне каталога. "
                f"Отсутствуют max_chat_id: {missing_list}{suffix}. "
                "Добавьте их на странице «Беседы» через «Обновить список бесед»."
            )

        inactive_ids = [chat.max_chat_id for chat in existing_by_max_id.values() if not chat.is_active]
        if inactive_ids:
            inactive_list = ", ".join(str(chat_id) for chat_id in inactive_ids[:10])
            suffix = "" if len(inactive_ids) <= 10 else f" и еще {len(inactive_ids) - 10}"
            raise ValidationException(
                "Нельзя отправлять в выключенные беседы. "
                f"Выключены max_chat_id: {inactive_list}{suffix}."
            )

        return [existing_by_max_id[chat_id] for chat_id in max_chat_ids]

    @staticmethod
    def _to_dto(queue_item: DeliveryQueue) -> DeliveryQueueItemDTO:
        return DeliveryQueueItemDTO(
            primary_key=queue_item.primary_key,
            message_primary_key=queue_item.message_primary_key,
            chat_primary_key=queue_item.chat_primary_key,
            max_chat_id=queue_item.chat.max_chat_id,
            chat_title=queue_item.chat.title,
            text=queue_item.message.text,
            scheduled_at=queue_item.scheduled_at,
            delivered_at=queue_item.delivered_at,
            status=queue_item.status,
            attempts=queue_item.attempts,
            last_error=queue_item.last_error,
        )

    @staticmethod
    def _broadcast_log_to_dto(
        log: BroadcastLog,
        message: Message | None,
        chat: Chat | None,
    ) -> DeliveryQueueItemDTO:
        status = "sent" if log.sent else "failed"
        text = MessageService.format_history_display_text(message)
        event_at = log.created_at
        return DeliveryQueueItemDTO(
            primary_key=log.primary_key,
            message_primary_key=log.message_primary_key or 0,
            chat_primary_key=chat.primary_key if chat is not None else 0,
            max_chat_id=log.chat_id,
            chat_title=chat.title if chat is not None else None,
            text=text,
            scheduled_at=event_at,
            delivered_at=event_at,
            status=status,
            attempts=1,
            last_error=None if log.sent else "Ошибка отправки",
            source=log.source,
        )
