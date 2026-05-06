from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dto.message import MessageCreateRequestDTO, MessageDTO, MessageUpdateRequestDTO
from app.core.exceptions import NotFoundException
from app.repositories.delivery_queue_repository import DeliveryQueueRepository
from app.models.message import Message
from app.repositories.message_repository import MessageRepository
from app.repositories.user_repository import UserRepository


class InvalidAuthorException(Exception):
    """Передан author_primary_key, которого нет в users."""


class MessageInUseException(Exception):
    """Message уже используется в delivery_queue и не может быть удалена."""


class MessageService:
    def __init__(
        self,
        session: AsyncSession,
        message_repository: MessageRepository,
        user_repository: UserRepository,
        delivery_queue_repository: DeliveryQueueRepository,
    ) -> None:
        self._session = session
        self._message_repository = message_repository
        self._user_repository = user_repository
        self._delivery_queue_repository = delivery_queue_repository

    async def create(self, payload: MessageCreateRequestDTO) -> MessageDTO:
        """
        Алгоритм создания Message:
        1) если передан author_primary_key, проверяем существование User;
        2) создаем запись messages;
        3) возвращаем DTO с внутренним primary_key для дальнейшего delivery pipeline.
        """
        if payload.author_primary_key is not None:
            author = await self._user_repository.get_by_id(
                self._session,
                payload.author_primary_key,
                raise_if_not_found=False,
            )
            if author is None:
                raise InvalidAuthorException()
        message = await self._message_repository.create(
            self._session,
            author_primary_key=payload.author_primary_key,
            text=payload.text,
        )
        return self._to_dto(message)

    async def get(self, primary_key: int) -> MessageDTO:
        """Читает Message по primary_key и возвращает NotFound, если записи нет."""
        message = await self._message_repository.get_by_id(
            self._session,
            primary_key,
            raise_if_not_found=False,
        )
        if message is None:
            raise NotFoundException()
        return self._to_dto(message)

    async def list(self) -> list[MessageDTO]:
        """Возвращает каталог Message для выбора message_primary_key в очереди доставки."""
        messages = await self._message_repository.get_all(self._session, order_by="primary_key")
        return [self._to_dto(message) for message in messages]

    async def update(self, primary_key: int, payload: MessageUpdateRequestDTO) -> MessageDTO:
        """Применяет частичное обновление Message (PATCH-поведение через exclude_unset)."""
        updates = payload.model_dump(exclude_unset=True)
        message = await self._message_repository.update(self._session, primary_key, **updates)
        if message is None:
            raise NotFoundException()
        return self._to_dto(message)

    async def delete(self, primary_key: int) -> None:
        """
        Алгоритм удаления Message:
        1) проверяем, что Message не используется в delivery_queue;
        2) если используется — блокируем удаление (MessageInUseException);
        3) если не используется — удаляем запись.
        """
        has_queue_items = await self._delivery_queue_repository.exists(
            self._session,
            {"message_primary_key": primary_key},
        )
        if has_queue_items:
            raise MessageInUseException()
        deleted = await self._message_repository.delete(self._session, primary_key)
        if not deleted:
            raise NotFoundException()

    @staticmethod
    def _to_dto(message: Message) -> MessageDTO:
        return MessageDTO(
            primary_key=message.primary_key,
            author_primary_key=message.author_primary_key,
            text=message.text,
        )
