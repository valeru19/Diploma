from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dto.chat import ChatCreateRequestDTO, ChatDTO, ChatUpdateRequestDTO
from app.core.exceptions import NotFoundException
from app.models.chat import Chat
from app.repositories.chat_repository import ChatRepository


class ChatService:
    def __init__(self, session: AsyncSession, chat_repository: ChatRepository) -> None:
        self._session = session
        self._chat_repository = chat_repository

    async def create(self, payload: ChatCreateRequestDTO) -> ChatDTO:
        """
        Алгоритм создания Chat:
        1) принимаем внешний max_chat_id и служебные поля;
        2) создаем локальную запись chats;
        3) возвращаем внутренний primary_key для связей в DeliveryQueue.
        """
        chat = await self._chat_repository.create(
            self._session,
            max_chat_id=payload.max_chat_id,
            title=payload.title,
            is_active=payload.is_active,
        )
        return self._to_dto(chat)

    async def get(self, primary_key: int) -> ChatDTO:
        """Читает Chat по внутреннему primary_key."""
        chat = await self._chat_repository.get_by_id(
            self._session,
            primary_key,
            raise_if_not_found=False,
        )
        if chat is None:
            raise NotFoundException()
        return self._to_dto(chat)

    async def list(self) -> list[ChatDTO]:
        """Возвращает список всех локальных чатов, доступных для доставки."""
        chats = await self._chat_repository.get_all(self._session, order_by="primary_key")
        return [self._to_dto(chat) for chat in chats]

    async def update(self, primary_key: int, payload: ChatUpdateRequestDTO) -> ChatDTO:
        """Обновляет служебные поля чата (например, title/is_active)."""
        updates = payload.model_dump(exclude_unset=True)
        chat = await self._chat_repository.update(self._session, primary_key, **updates)
        if chat is None:
            raise NotFoundException()
        return self._to_dto(chat)

    async def delete(self, primary_key: int) -> None:
        """Удаляет Chat по внутреннему ID."""
        deleted = await self._chat_repository.delete(self._session, primary_key)
        if not deleted:
            raise NotFoundException()

    @staticmethod
    def _to_dto(chat: Chat) -> ChatDTO:
        return ChatDTO(
            primary_key=chat.primary_key,
            max_chat_id=chat.max_chat_id,
            title=chat.title,
            is_active=chat.is_active,
        )
