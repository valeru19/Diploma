from datetime import UTC, datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.api.services.delivery_service import DeliveryService
from app.core.exceptions import ValidationException


def _build_service() -> DeliveryService:
    return DeliveryService(
        session=AsyncMock(),
        chat_repository=MagicMock(),
        message_repository=MagicMock(),
        delivery_queue_repository=MagicMock(),
        broadcast_repository=MagicMock(),
    )


@pytest.mark.asyncio
async def test_create_scheduled_deliveries_requires_scheduled_at() -> None:
    service = _build_service()
    with pytest.raises(ValidationException, match="scheduled_at"):
        await service.create_scheduled_deliveries(
            message_primary_key=1,
            chat_ids=[10],
            source="api",
            scheduled_at=None,
        )


@pytest.mark.asyncio
async def test_create_scheduled_deliveries_requires_future_time() -> None:
    service = _build_service()
    past = datetime.now(UTC) - timedelta(minutes=5)
    with pytest.raises(ValidationException, match="будущем"):
        await service.create_scheduled_deliveries(
            message_primary_key=1,
            chat_ids=[10],
            source="api",
            scheduled_at=past,
        )


@pytest.mark.asyncio
async def test_list_delivery_queue_page_delegates_to_repository() -> None:
    session = AsyncMock()
    repo = MagicMock()
    repo.get_items_paginated = AsyncMock(return_value=([], 0))
    broadcast_repo = MagicMock()
    service = DeliveryService(
        session=session,
        chat_repository=MagicMock(),
        message_repository=MagicMock(),
        delivery_queue_repository=repo,
        broadcast_repository=broadcast_repo,
    )

    page = await service.list_delivery_queue_page(skip=5, limit=20)

    assert page.items == []
    assert page.total == 0
    repo.get_items_paginated.assert_awaited_once_with(session, skip=5, limit=20, scope="queue")
    broadcast_repo.list_history_paginated.assert_not_called()


@pytest.mark.asyncio
async def test_list_delivery_queue_page_history_uses_broadcast_logs() -> None:
    from datetime import UTC, datetime

    session = AsyncMock()
    queue_repo = MagicMock()
    queue_repo.get_items_paginated = AsyncMock()
    broadcast_repo = MagicMock()
    event_at = datetime(2026, 5, 20, 12, 0, tzinfo=UTC)
    log = MagicMock()
    log.primary_key = 99
    log.message_primary_key = 7
    log.chat_id = -100
    log.sent = 1
    log.failed = 0
    log.source = "delivery_worker"
    log.created_at = event_at
    message = MagicMock()
    message.text = "Привет"
    message.media_links = []
    message.media_asset = None
    chat = MagicMock()
    chat.primary_key = 3
    chat.title = "Группа"
    broadcast_repo.list_history_paginated = AsyncMock(return_value=([(log, message, chat)], 1))
    service = DeliveryService(
        session=session,
        chat_repository=MagicMock(),
        message_repository=MagicMock(),
        delivery_queue_repository=queue_repo,
        broadcast_repository=broadcast_repo,
    )

    page = await service.list_delivery_queue_page(skip=0, limit=10, scope="history")

    assert page.total == 1
    assert len(page.items) == 1
    item = page.items[0]
    assert item.primary_key == 99
    assert item.status == "sent"
    assert item.text == "Привет"
    assert item.source == "delivery_worker"
    assert item.chat_title == "Группа"
    queue_repo.get_items_paginated.assert_not_called()
    broadcast_repo.list_history_paginated.assert_awaited_once_with(session, skip=0, limit=10)


def _chat_mock(max_chat_id: int = -1, primary_key: int = 10) -> MagicMock:
    chat = MagicMock()
    chat.primary_key = primary_key
    chat.max_chat_id = max_chat_id
    return chat


@pytest.mark.asyncio
async def test_schedule_creates_when_no_existing_row() -> None:
    session = AsyncMock()
    future = datetime.now(UTC) + timedelta(hours=1)
    chat = _chat_mock()
    msg = MagicMock()
    msg.primary_key = 7

    msg_repo = MagicMock()
    msg_repo.get_by_id = AsyncMock(return_value=msg)
    chat_repo = MagicMock()
    chat_repo.find_many_by_conditions = AsyncMock(return_value=[chat])

    dq_item = MagicMock()
    dq_item.primary_key = 100
    dq_item.chat_primary_key = chat.primary_key

    dq_repo = MagicMock()
    dq_repo.find_by_conditions = AsyncMock(return_value=None)
    dq_repo.create = AsyncMock(return_value=dq_item)
    dq_repo.find_many_by_conditions = AsyncMock(return_value=[dq_item])

    service = DeliveryService(session, chat_repo, msg_repo, dq_repo, MagicMock())
    result = await service.schedule(7, [chat.max_chat_id], "api", future)

    assert result.created_count == 1
    assert result.updated_count == 0
    dq_repo.create.assert_awaited_once()
    session.flush.assert_not_awaited()


@pytest.mark.asyncio
async def test_schedule_updates_pending_row() -> None:
    session = AsyncMock()
    future = datetime.now(UTC) + timedelta(hours=2)
    chat = _chat_mock()
    msg = MagicMock()
    msg.primary_key = 7

    existing = MagicMock()
    existing.primary_key = 55
    existing.status = "pending"

    row = MagicMock()
    dq_item = MagicMock()
    dq_item.primary_key = 55
    dq_item.chat_primary_key = chat.primary_key

    msg_repo = MagicMock()
    msg_repo.get_by_id = AsyncMock(return_value=msg)
    chat_repo = MagicMock()
    chat_repo.find_many_by_conditions = AsyncMock(return_value=[chat])
    dq_repo = MagicMock()
    dq_repo.find_by_conditions = AsyncMock(return_value=existing)
    dq_repo.find_many_by_conditions = AsyncMock(return_value=[dq_item])
    session.get = AsyncMock(return_value=row)

    service = DeliveryService(session, chat_repo, msg_repo, dq_repo, MagicMock())
    result = await service.schedule(7, [chat.max_chat_id], "api", future)

    assert result.created_count == 0
    assert result.updated_count == 1
    dq_repo.create.assert_not_called()
    assert row.scheduled_at == future
    session.flush.assert_awaited_once()


@pytest.mark.asyncio
async def test_schedule_resets_sent_row_for_reschedule() -> None:
    session = AsyncMock()
    future = datetime.now(timezone.utc) + timedelta(days=1)
    chat = _chat_mock()
    msg = MagicMock()
    msg.primary_key = 7

    existing = MagicMock()
    existing.primary_key = 55
    existing.status = "sent"

    row = MagicMock()
    dq_item = MagicMock()
    dq_item.primary_key = 55
    dq_item.chat_primary_key = chat.primary_key

    msg_repo = MagicMock()
    msg_repo.get_by_id = AsyncMock(return_value=msg)
    chat_repo = MagicMock()
    chat_repo.find_many_by_conditions = AsyncMock(return_value=[chat])
    dq_repo = MagicMock()
    dq_repo.find_by_conditions = AsyncMock(return_value=existing)
    dq_repo.find_many_by_conditions = AsyncMock(return_value=[dq_item])
    session.get = AsyncMock(return_value=row)

    service = DeliveryService(session, chat_repo, msg_repo, dq_repo, MagicMock())
    result = await service.schedule(7, [chat.max_chat_id], "api", future)

    assert result.created_count == 0
    assert result.updated_count == 1
    assert row.status == "pending"
    assert row.scheduled_at == future
    assert row.delivered_at is None
    assert row.attempts == 0
    assert row.last_error is None


@pytest.mark.asyncio
async def test_schedule_rejects_when_queued() -> None:
    session = AsyncMock()
    future = datetime.now(UTC) + timedelta(hours=1)
    chat = _chat_mock()
    msg = MagicMock()
    msg.primary_key = 7

    existing = MagicMock()
    existing.primary_key = 55
    existing.status = "queued"

    msg_repo = MagicMock()
    msg_repo.get_by_id = AsyncMock(return_value=msg)
    chat_repo = MagicMock()
    chat_repo.find_many_by_conditions = AsyncMock(return_value=[chat])
    dq_repo = MagicMock()
    dq_repo.find_by_conditions = AsyncMock(return_value=existing)

    service = DeliveryService(session, chat_repo, msg_repo, dq_repo, MagicMock())
    with pytest.raises(ValidationException, match="уже в обработке"):
        await service.schedule(7, [chat.max_chat_id], "api", future)
