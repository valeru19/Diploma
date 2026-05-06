import asyncio
from datetime import datetime, timezone

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import selectinload

from app.bot.client import MaxApiClient
from app.core.config import get_settings
from app.models.broadcast_log import BroadcastLog
from app.models.chat import Chat
from app.models.delivery_queue import DeliveryQueue
from app.models.message import Message
from app.utils.logger import get_logger
from app.worker.celery_app import celery_app

logger = get_logger(__name__)
settings = get_settings()


def _add_broadcast_log(
    session: AsyncSession,
    *,
    message: Message,
    chat: Chat,
    sent: int,
    failed: int,
) -> None:
    session.add(
        BroadcastLog(
            initiated_by=message.author_primary_key or 0,
            message_primary_key=message.primary_key,
            chat_id=chat.max_chat_id,
            sent=sent,
            failed=failed,
            source="delivery_worker",
        )
    )


def _make_worker_session_factory() -> tuple[AsyncEngine, async_sessionmaker[AsyncSession]]:
    """
    Создает engine/session_factory в рамках текущего event loop задачи Celery.

    В worker-режиме задачи вызываются через asyncio.run(), который создает новый loop
    на каждый запуск. Поэтому нельзя безопасно переиспользовать глобальный AsyncEngine
    между задачами — это приводит к "Future attached to a different loop".
    """
    engine = create_async_engine(settings.database_url, pool_pre_ping=True)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    return engine, session_factory


async def _dispatch_due_delivery_queue_items() -> int:
    """
    Алгоритм диспетчеризации:
    1) выбирает pending-элементы, у которых scheduled_at <= now (UTC);
    2) помечает их как queued и фиксирует транзакцию;
    3) отправляет в Celery отдельную задачу send_delivery_queue_item для каждого элемента.
    """
    engine, session_factory = _make_worker_session_factory()
    try:
        async with session_factory() as session:
            # now: datetime с tz=UTC, единая временная точка отбора.
            now = datetime.now(timezone.utc)
            # stmt: SQLAlchemy Select[DeliveryQueue] с лимитом батча.
            stmt = (
                select(DeliveryQueue)
                .where(DeliveryQueue.status == "pending", DeliveryQueue.scheduled_at <= now)
                .order_by(DeliveryQueue.scheduled_at.asc())
                .limit(settings.celery_dispatch_batch_size)
            )
            result = await session.execute(stmt)
            # queue_items: list[DeliveryQueue], кандидаты в обработку текущего тика.
            queue_items = list(result.scalars().all())

            for item in queue_items:
                item.status = "queued"

            await session.commit()
    finally:
        await engine.dispose()

    for item in queue_items:
        send_delivery_queue_item.delay(item.primary_key)

    return len(queue_items)


@celery_app.task(name="app.worker.tasks.dispatch_due_delivery_queue_items")
def dispatch_due_delivery_queue_items() -> int:
    """Периодически ищет записи очереди, которые пора отправлять."""
    return asyncio.run(_dispatch_due_delivery_queue_items())


async def _send_delivery_queue_item(queue_item_primary_key: int) -> None:
    """Отправляет один элемент очереди в MAX API и обновляет итоговый статус."""
    engine, session_factory = _make_worker_session_factory()
    try:
        async with session_factory() as session:
            stmt = (
                select(DeliveryQueue)
                .options(
                    selectinload(DeliveryQueue.chat),
                    selectinload(DeliveryQueue.message),
                )
                .where(DeliveryQueue.primary_key == queue_item_primary_key)
            )
            result = await session.execute(stmt)
            # queue_item: DeliveryQueue | None, загружается вместе с chat/message.
            queue_item = result.scalar_one_or_none()

            if queue_item is None:
                logger.warning("delivery_queue_item_not_found", queue_item_primary_key=queue_item_primary_key)
                return

            if queue_item.status in {"sent", "cancelled"}:
                return

            # attempts: int, увеличиваем перед сетевым вызовом для корректной диагностики.
            queue_item.status = "processing"
            queue_item.attempts += 1
            await session.flush()

            # chat/message: связанные ORM-сущности, нужны для target id и текста отправки.
            chat: Chat = queue_item.chat
            message: Message = queue_item.message

            if not chat.is_active:
                queue_item.status = "failed"
                queue_item.last_error = "Chat is inactive"
                _add_broadcast_log(session, message=message, chat=chat, sent=0, failed=1)
                await session.commit()
                return

            # client: локальный MaxApiClient на время задачи; закрывается в finally.
            client = MaxApiClient(
                base_url=settings.max_api_base_url,
                token=settings.max_token,
                timeout=settings.max_request_timeout,
            )
            try:
                # Передаем внешний chat.max_chat_id и message.text в MAX API.
                await client.send_chat_message(chat_id=chat.max_chat_id, text=message.text)
                queue_item.status = "sent"
                queue_item.delivered_at = datetime.now(timezone.utc)
                queue_item.last_error = None
                _add_broadcast_log(session, message=message, chat=chat, sent=1, failed=0)
                await session.commit()
            except httpx.HTTPError as exc:
                queue_item.status = "failed"
                queue_item.last_error = str(exc)[:1000]
                _add_broadcast_log(session, message=message, chat=chat, sent=0, failed=1)
                await session.commit()
            finally:
                await client.aclose()
    finally:
        await engine.dispose()


@celery_app.task(name="app.worker.tasks.send_delivery_queue_item")
def send_delivery_queue_item(queue_item_primary_key: int) -> None:
    """Отправляет одно сообщение из очереди в конкретную беседу."""
    asyncio.run(_send_delivery_queue_item(queue_item_primary_key))
