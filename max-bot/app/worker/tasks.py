import asyncio
from datetime import datetime, timezone

import httpx
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.bot.client import MaxApiClient
from app.core.config import get_settings
from app.core.db_helper import db_helper
from app.models.chat import Chat
from app.models.delivery_queue import DeliveryQueue
from app.models.message import Message
from app.utils.logger import get_logger
from app.worker.celery_app import celery_app

logger = get_logger(__name__)
settings = get_settings()


async def _dispatch_due_delivery_queue_items() -> int:
    async with db_helper.session_factory() as session:
        now = datetime.now(timezone.utc)
        stmt = (
            select(DeliveryQueue)
            .where(DeliveryQueue.status == "pending", DeliveryQueue.scheduled_at <= now)
            .order_by(DeliveryQueue.scheduled_at.asc())
            .limit(settings.celery_dispatch_batch_size)
        )
        result = await session.execute(stmt)
        queue_items = list(result.scalars().all())

        for item in queue_items:
            item.status = "queued"

        await session.commit()

    for item in queue_items:
        send_delivery_queue_item.delay(item.primary_key)

    return len(queue_items)


@celery_app.task(name="app.worker.tasks.dispatch_due_delivery_queue_items")
def dispatch_due_delivery_queue_items() -> int:
    """Периодически ищет записи очереди, которые пора отправлять."""
    return asyncio.run(_dispatch_due_delivery_queue_items())


async def _send_delivery_queue_item(queue_item_primary_key: int) -> None:
    async with db_helper.session_factory() as session:
        stmt = (
            select(DeliveryQueue)
            .options(
                selectinload(DeliveryQueue.chat),
                selectinload(DeliveryQueue.message),
            )
            .where(DeliveryQueue.primary_key == queue_item_primary_key)
        )
        result = await session.execute(stmt)
        queue_item = result.scalar_one_or_none()

        if queue_item is None:
            logger.warning("delivery_queue_item_not_found", queue_item_primary_key=queue_item_primary_key)
            return

        if queue_item.status in {"sent", "cancelled"}:
            return

        queue_item.status = "processing"
        queue_item.attempts += 1
        await session.flush()

        chat: Chat = queue_item.chat
        message: Message = queue_item.message

        if not chat.is_active:
            queue_item.status = "failed"
            queue_item.last_error = "Chat is inactive"
            await session.commit()
            return

        client = MaxApiClient(
            base_url=settings.max_api_base_url,
            token=settings.max_token,
            timeout=settings.max_request_timeout,
        )
        try:
            await client.send_chat_message(chat_id=chat.max_chat_id, text=message.text)
            queue_item.status = "sent"
            queue_item.delivered_at = datetime.now(timezone.utc)
            queue_item.last_error = None
            await session.commit()
        except httpx.HTTPError as exc:
            queue_item.status = "failed"
            queue_item.last_error = str(exc)[:1000]
            await session.commit()
        finally:
            await client.aclose()


@celery_app.task(name="app.worker.tasks.send_delivery_queue_item")
def send_delivery_queue_item(queue_item_primary_key: int) -> None:
    """Отправляет одно сообщение из очереди в конкретную беседу."""
    asyncio.run(_send_delivery_queue_item(queue_item_primary_key))
