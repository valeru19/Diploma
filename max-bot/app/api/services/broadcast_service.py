import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.client import MaxApiClient
from app.api.dto.broadcast import BroadcastResultDTO
from app.repositories.broadcast_repository import BroadcastRepository
from app.utils.rate_limiter import SimpleRateLimiter


class BroadcastService:
    """
    Use-case нода минимального бота.

    Сервис не знает про FastAPI, Docker или DI. Его задача прикладная:
    получить беседы из MAX API, отправить сообщение и сохранить результат.
    Такой слой удобно тестировать отдельно от сетевого runtime.
    """

    def __init__(
        self,
        client: MaxApiClient,
        limiter: SimpleRateLimiter,
        session: AsyncSession,
        repository: BroadcastRepository,
    ) -> None:
        # MaxApiClient: HTTP-адаптер внешнего MAX API.
        self._client = client
        # SimpleRateLimiter: ограничивает частоту исходящих запросов к MAX API.
        self._limiter = limiter
        # AsyncSession: транзакционный контекст текущего запроса.
        self._session = session
        # BroadcastRepository: запись результата каждой попытки отправки.
        self._repository = repository

    @staticmethod
    def _extract_chat_id(item: dict) -> int | None:
        """
        Достает chat_id из элемента ответа MAX API.

        MAX может вернуть идентификатор как `chat_id`, `id`, число или числовую
        строку. Отдельно поддерживаем отрицательные id, потому что групповые
        беседы MAX могут приходить именно в таком формате.
        """

        # raw_chat_id: Any | None, извлекаем из разных форматов ответа MAX API.
        raw_chat_id = item.get("chat_id") or item.get("id")
        if isinstance(raw_chat_id, int):
            return raw_chat_id
        if isinstance(raw_chat_id, str) and raw_chat_id.lstrip("-").isdigit():
            return int(raw_chat_id)
        return None

    async def broadcast_to_chat(self, initiated_by: int, chat_id: int, text: str, source: str) -> BroadcastResultDTO:
        """
        Алгоритм отправки в один чат:
        1) дожидаемся слота rate limiter;
        2) отправляем сообщение в MAX API;
        3) фиксируем результат (sent/failed) в BroadcastLog;
        4) возвращаем DTO-результат попытки.
        """

        # sent/failed: бинарные счетчики результата одной попытки.
        sent = 0
        failed = 0
        await self._limiter.wait()
        try:
            await self._client.send_chat_message(chat_id=chat_id, text=text)
            sent = 1
        except httpx.HTTPError:
            failed = 1

        await self._repository.create(
            self._session,
            initiated_by=initiated_by,
            message_primary_key=None,
            chat_id=chat_id,
            sent=sent,
            failed=failed,
            source=source,
        )
        return BroadcastResultDTO(sent=sent, failed=failed)

    async def broadcast_startup_message(self, text: str) -> BroadcastResultDTO:
        """
        Алгоритм стартовой рассылки:
        1) запрашиваем список чатов у MAX API;
        2) валидируем/извлекаем chat_id из каждого элемента;
        3) для валидных чатов вызываем broadcast_to_chat();
        4) агрегируем суммарные sent/failed по всем попыткам.
        """

        # sent/failed: агрегированная статистика по всем чатам.
        sent = 0
        failed = 0
        # chats_payload: dict от MAX API, ожидаем ключ "chats" -> list.
        chats_payload = await self._client.get_chats()
        for item in chats_payload.get("chats", []):
            if not isinstance(item, dict):
                failed += 1
                continue

            # chat_id: int | None, валидный id нужен для отправки и журнала.
            chat_id = self._extract_chat_id(item)
            if chat_id is None:
                failed += 1
                continue

            result = await self.broadcast_to_chat(
                initiated_by=0,
                chat_id=chat_id,
                text=text,
                source="startup",
            )
            sent += result.sent
            failed += result.failed

        return BroadcastResultDTO(sent=sent, failed=failed)
