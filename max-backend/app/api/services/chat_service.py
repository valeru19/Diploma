import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dto.chat import (
    ChatCreateRequestDTO,
    ChatDTO,
    ChatUpdateRequestDTO,
    MaxPlatformChatDTO,
)
from app.bot.chat_catalog_sync import sync_chats_catalog_add_only
from app.bot.client import MaxApiClient
from app.bot.max_chat_payload import extract_chat_id, extract_chat_title
from app.core.exceptions import MaxPlatformUnavailableException, NotFoundException, ValidationException
from app.models.chat import Chat
from app.repositories.chat_repository import ChatRepository
from app.repositories.delivery_queue_repository import DeliveryQueueRepository


class ChatService:
    """
    Локальный каталог чатов и интеграция со списком бесед MAX API.

    CRUD по таблице chats; sync создаёт недостающие строки для worker и deliveries.
    """

    def __init__(
        self,
        session: AsyncSession,
        chat_repository: ChatRepository,
        delivery_queue_repository: DeliveryQueueRepository,
        max_client: MaxApiClient,
    ) -> None:
        self._session = session
        self._chat_repository = chat_repository
        self._delivery_queue_repository = delivery_queue_repository
        self._max_client = max_client

    async def create(self, payload: ChatCreateRequestDTO) -> ChatDTO:
        """
        Алгоритм создания Chat:
        1) принимаем внешний max_chat_id и служебные поля;
        2) создаем локальную запись chats;
        3) возвращаем внутренний primary_key для связей в DeliveryQueue.
        """
        duplicate = await self._chat_repository.find_by_conditions(
            self._session,
            {"max_chat_id": payload.max_chat_id},
            raise_if_not_found=False,
        )
        if duplicate is not None:
            raise ValidationException(
                "Беседа с таким max_chat_id уже есть в каталоге. "
                "Используйте существующую запись или измените идентификатор."
            )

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
            raise NotFoundException("Chat not found")
        return self._to_dto(chat)

    async def list_catalog(self) -> list[ChatDTO]:
        """Возвращает список всех локальных чатов, доступных для доставки."""
        chats = await self._chat_repository.get_all(self._session, order_by="primary_key")
        return [self._to_dto(chat) for chat in chats]

    async def sync_platform_chats_into_catalog(self) -> int:
        """
        Немедленно подтянуть новые беседы из MAX (где состоит бот) в локальный каталог.

        Тот же add-only смысл, что у Celery `sync_bot_chats_into_catalog`, но в HTTP-запросе
        для мини-приложения (страница «Беседы»).
        """
        try:
            payload = await self._max_client.get_chats()
        except httpx.HTTPError as exc:
            raise MaxPlatformUnavailableException() from exc
        raw_items = payload.get("chats", [])
        return await sync_chats_catalog_add_only(self._session, self._chat_repository, raw_items)

    async def list_platform_bot_chats(self) -> list[MaxPlatformChatDTO]:
        """
        Беседы из MAX API, в которых состоит бот (тот же источник, что стартовая рассылка).

        Локальный каталог `chats` может быть пустым: стартовая рассылка не создаёт там строки.
        """
        try:
            payload = await self._max_client.get_chats()
        except httpx.ConnectError as exc:
            raise MaxPlatformUnavailableException() from exc
        raw_items = payload.get("chats", [])
        if not isinstance(raw_items, list):
            return []

        local = await self._chat_repository.get_all(self._session, order_by="primary_key")
        by_max: dict[int, Chat] = {c.max_chat_id: c for c in local}

        out: list[MaxPlatformChatDTO] = []
        seen: set[int] = set()
        for item in raw_items:
            if not isinstance(item, dict):
                continue
            cid = extract_chat_id(item)
            if cid is None or cid in seen:
                continue
            seen.add(cid)
            title = extract_chat_title(item)
            catalog = by_max.get(cid)
            out.append(
                MaxPlatformChatDTO(
                    max_chat_id=cid,
                    title=title,
                    in_catalog=catalog is not None,
                    catalog_primary_key=catalog.primary_key if catalog else None,
                    catalog_is_active=catalog.is_active if catalog is not None else None,
                )
            )
        return out

    async def update(self, primary_key: int, payload: ChatUpdateRequestDTO) -> ChatDTO:
        """Обновляет служебные поля чата (например, title/is_active)."""
        updates = payload.model_dump(exclude_unset=True)
        chat = await self._chat_repository.update(self._session, primary_key, **updates)
        if chat is None:
            raise NotFoundException("Chat not found")
        return self._to_dto(chat)

    async def delete(self, primary_key: int) -> None:
        """
        Безвозвратное удаление беседы: сначала бот выходит из неё в MAX,
        затем чистим очередь доставки и локальную запись.

        Пока бот не в беседе, авто-синхронизация её не вернёт — беседа появится
        снова только после ручного добавления бота в группу.
        """
        chat = await self._chat_repository.get_by_id(
            self._session,
            primary_key,
            raise_if_not_found=False,
        )
        if chat is None:
            raise NotFoundException("Chat not found")

        await self._leave_max_chat(chat.max_chat_id)

        await self._delivery_queue_repository.delete_by_chat_primary_key(self._session, primary_key)
        deleted = await self._chat_repository.delete(self._session, primary_key)
        if not deleted:
            raise NotFoundException("Chat not found")

    async def _leave_max_chat(self, max_chat_id: int) -> None:
        """
        Выводит бота из беседы MAX. Идемпотентно: 403/404 (бот уже не участник) —
        не ошибка. При сетевом сбое/ошибке MAX поднимаем исключение, чтобы не
        удалять локальную запись (иначе беседа вернётся при следующей синхронизации).
        """
        try:
            await self._max_client.leave_chat(max_chat_id)
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code in (403, 404):
                return
            raise MaxPlatformUnavailableException(
                "Не удалось вывести бота из беседы в MAX. Повторите попытку позже."
            ) from exc
        except httpx.HTTPError as exc:
            raise MaxPlatformUnavailableException(
                "Не удалось вывести бота из беседы в MAX. Повторите попытку позже."
            ) from exc

    @staticmethod
    def _to_dto(chat: Chat) -> ChatDTO:
        return ChatDTO(
            primary_key=chat.primary_key,
            max_chat_id=chat.max_chat_id,
            title=chat.title,
            is_active=chat.is_active,
        )
