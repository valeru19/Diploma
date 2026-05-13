from datetime import UTC, datetime, timedelta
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
    repo.get_queue_items_paginated = AsyncMock(return_value=([], 0))
    service = DeliveryService(
        session=session,
        chat_repository=MagicMock(),
        message_repository=MagicMock(),
        delivery_queue_repository=repo,
    )

    page = await service.list_delivery_queue_page(skip=5, limit=20)

    assert page.items == []
    assert page.total == 0
    repo.get_queue_items_paginated.assert_awaited_once_with(session, skip=5, limit=20)
