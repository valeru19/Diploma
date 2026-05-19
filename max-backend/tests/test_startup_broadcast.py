from typing import cast
from unittest.mock import AsyncMock

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.services.broadcast_service import BroadcastService
from app.bot.client import MaxApiClient
from app.repositories.broadcast_repository import BroadcastRepository
from app.utils.rate_limiter import SimpleRateLimiter


class FakeMaxClient:
    """Тестовый MAX-клиент для проверки стартовой рассылки без сетевых запросов."""

    def __init__(self) -> None:
        self.sent_chat_ids: list[int] = []

    async def get_chats(self) -> dict:
        return {"chats": [{"chat_id": 10}, {"id": "20"}]}

    async def send_chat_message(self, chat_id: int, text: str) -> dict:
        self.sent_chat_ids.append(chat_id)
        return {"ok": True}


class FakeLimiter:
    """Тестовый limiter без задержек."""

    async def wait(self) -> None:
        return None


class FakeRepository:
    """Тестовый журнал рассылок, который сохраняет входные параметры в память."""

    def __init__(self) -> None:
        self.logs: list[dict] = []

    async def create(self, _session, **kwargs):
        self.logs.append(kwargs)
        return kwargs


@pytest.mark.asyncio
async def test_startup_broadcast_sends_message_to_joined_chats() -> None:
    client = FakeMaxClient()
    repository = FakeRepository()
    service = BroadcastService(
        client=cast(MaxApiClient, client),
        limiter=cast(SimpleRateLimiter, FakeLimiter()),
        session=cast(AsyncSession, AsyncMock(spec=AsyncSession)),
        repository=cast(BroadcastRepository, repository),
    )

    result = await service.broadcast_startup_message("Старт")

    assert result.sent == 2
    assert result.failed == 0
    assert client.sent_chat_ids == [10, 20]
    assert [item["source"] for item in repository.logs] == ["startup", "startup"]
