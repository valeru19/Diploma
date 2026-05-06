import httpx


class MaxApiClient:
    """
    Integration-нода MAX API.

    Внешняя платформа намеренно спрятана за небольшим адаптером. Остальная
    кодовая база вызывает методы `get_chats()` и `send_chat_message()`, не
    работая напрямую с URL, headers, query params и HTTP-исключениями.
    """

    def __init__(self, base_url: str, token: str, timeout: float = 10.0) -> None:
        # _client: httpx.AsyncClient, переиспользует соединения между запросами.
        self._client = httpx.AsyncClient(
            base_url=base_url,
            timeout=timeout,
            headers={"Authorization": token, "Content-Type": "application/json"},
        )

    async def get_chats(self) -> dict:
        """Возвращает беседы, куда добавлен бот; используется стартовым сценарием."""

        # response: httpx.Response с JSON-списком чатов MAX API.
        response = await self._client.get("/chats")
        response.raise_for_status()
        return response.json()

    async def send_chat_message(self, chat_id: int, text: str) -> dict:
        """
        Отправляет сообщение в беседу MAX по chat_id.

        Метод оставляет `raise_for_status()`, чтобы сервисный слой мог отличить
        успешную отправку от ошибки платформы и записать корректную статистику.
        """

        # chat_id: внешний int идентификатор беседы MAX.
        # text: str контент сообщения, передается в JSON body.
        response = await self._client.post("/messages", params={"chat_id": chat_id}, json={"text": text})
        response.raise_for_status()
        return response.json()

    async def aclose(self) -> None:
        """Закрывает HTTP-клиент при остановке приложения."""

        await self._client.aclose()
