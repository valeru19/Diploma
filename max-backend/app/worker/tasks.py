"""
Celery-задачи доставки сообщений в MAX.

Жизненный цикл delivery_queues.status:
  pending → (beat) claim → queued → processing → sent | failed
                              ↘ retrying → (Celery retry) → sent | failed

Beat: dispatch_due_delivery_queue_items — FOR UPDATE SKIP LOCKED, затем send_delivery_queue_item.delay.
Worker: upload медиа, группировка (media_delivery), POST /messages, retry при attachment.not.ready.
"""

import asyncio
import random
from datetime import datetime, timezone
from pathlib import Path

import httpx
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import selectinload

from app.bot.chat_catalog_sync import sync_chats_catalog_add_only
from app.bot.client import MaxApiClient
from app.bot.media_delivery import (
    deliver_message_with_media_to_chat,
    format_delivery_http_error,
    is_attachment_not_ready_error,
)
from app.core.config import get_settings
from app.models.broadcast_log import BroadcastLog
from app.models.chat import Chat
from app.models.delivery_queue import DeliveryQueue
from app.models.media_asset import MediaAsset
from app.models.message import Message
from app.models.message_media_link import MessageMediaLink
from app.repositories.chat_repository import ChatRepository
from app.repositories.delivery_queue_repository import DeliveryQueueRepository
from app.storage.local_media_storage import LocalMediaStorage
from app.utils.logger import get_logger
from app.worker.celery_app import celery_app

logger = get_logger(__name__)
settings = get_settings()


def _is_retryable_delivery_error(exc: httpx.HTTPError) -> bool:
    """Сетевые сбои, 5xx, 429 и attachment.not.ready — повторять через Celery."""
    if isinstance(exc, httpx.TransportError):
        return True
    if is_attachment_not_ready_error(exc):
        return True
    if isinstance(exc, httpx.HTTPStatusError):
        status_code = exc.response.status_code
        if status_code in (429, 502, 503, 504):
            return True
    return False


def _celery_retry_countdown(exc: httpx.HTTPError, retries: int) -> int:
    """Для doc/file — длиннее пауза, чем экспонента 2^n сек (MAX обрабатывает вложение)."""
    if is_attachment_not_ready_error(exc):
        base = settings.delivery_attachment_not_ready_retry_min_seconds
        return min(settings.delivery_retry_backoff_max_seconds, base * (2**retries))
    base_delay = 2**retries
    jitter = random.uniform(0, 1)
    return min(settings.delivery_retry_backoff_max_seconds, int(base_delay + jitter))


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
    engine = create_async_engine(settings.database_url, pool_pre_ping=True)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    return engine, session_factory


async def _dispatch_due_delivery_queue_items() -> int:
    engine, session_factory = _make_worker_session_factory()
    claimed_ids: list[int] = []
    try:
        async with session_factory() as session:
            now = datetime.now(timezone.utc)
            repository = DeliveryQueueRepository()
            claimed = await repository.claim_due_pending_for_dispatch(
                session,
                scheduled_before=now,
                limit=settings.celery_dispatch_batch_size,
            )
            await session.commit()
            claimed_ids = [item.primary_key for item in claimed]
    finally:
        await engine.dispose()

    for queue_item_primary_key in claimed_ids:
        send_delivery_queue_item.delay(queue_item_primary_key)

    if claimed_ids:
        logger.info("delivery_dispatch_claimed", count=len(claimed_ids), ids=claimed_ids)

    return len(claimed_ids)


@celery_app.task(name="app.worker.tasks.dispatch_due_delivery_queue_items")
def dispatch_due_delivery_queue_items() -> int:
    return asyncio.run(_dispatch_due_delivery_queue_items())


async def _sync_bot_chats_into_catalog() -> int:
    """
    Авто-загрузка каталога: создаёт строки `chats` для бесед MAX, где состоит бот.

    Add-only: ничего не удаляем (ответ GET /chats может быть частичным/постраничным),
    поэтому беседа, из которой бот вышел, просто не приходит в списке и не пересоздаётся.
    Удаление беседы из каталога делает ChatService.delete (вывод бота из беседы).
    """
    client = MaxApiClient(
        base_url=settings.max_api_base_url,
        token=settings.max_token,
        timeout=settings.max_request_timeout,
    )
    try:
        payload = await client.get_chats()
    except httpx.HTTPError as exc:
        logger.warning("chat_catalog_sync_max_unavailable", error=str(exc))
        return 0
    finally:
        await client.aclose()

    raw_items = payload.get("chats", [])
    if not isinstance(raw_items, list):
        return 0

    engine, session_factory = _make_worker_session_factory()
    added = 0
    try:
        async with session_factory() as session:
            repository = ChatRepository()
            added = await sync_chats_catalog_add_only(session, repository, raw_items)
            await session.commit()
    finally:
        await engine.dispose()

    if added:
        logger.info("chat_catalog_sync_added", count=added)
    return added


@celery_app.task(name="app.worker.tasks.sync_bot_chats_into_catalog")
def sync_bot_chats_into_catalog() -> int:
    return asyncio.run(_sync_bot_chats_into_catalog())


async def _send_message_via_max(
    client: MaxApiClient,
    message: Message,
    chat: Chat,
    redis: Redis | None,
) -> None:
    storage = LocalMediaStorage(Path(settings.media_upload_root))
    asset_paths: list[tuple[MediaAsset, Path]] = []
    if message.media_links:
        for link in sorted(message.media_links, key=lambda item: item.sort_order):
            asset_paths.append((link.media_asset, storage.resolve_relative_path(link.media_asset.file_path)))
    elif message.media_asset is not None:
        asset_paths.append(
            (message.media_asset, storage.resolve_relative_path(message.media_asset.file_path)),
        )

    text = message.text.strip() if message.text else ""
    await deliver_message_with_media_to_chat(
        client,
        redis,
        settings,
        chat_id=chat.max_chat_id,
        text=text,
        assets=asset_paths,
    )


async def _mark_delivery_failed_final(queue_item_primary_key: int, error_text: str) -> None:
    """После исчерпания Celery-retry переводит запись в failed."""
    engine, session_factory = _make_worker_session_factory()
    try:
        async with session_factory() as session:
            queue_item = await session.get(DeliveryQueue, queue_item_primary_key)
            if queue_item is None or queue_item.status in {"sent", "cancelled"}:
                return
            queue_item.status = "failed"
            queue_item.last_error = error_text[:1000]
            await session.commit()
    finally:
        await engine.dispose()


async def _send_delivery_queue_item(queue_item_primary_key: int) -> None:
    engine, session_factory = _make_worker_session_factory()
    try:
        async with session_factory() as session:
            stmt = (
                select(DeliveryQueue)
                .options(
                    selectinload(DeliveryQueue.chat),
                    selectinload(DeliveryQueue.message)
                    .selectinload(Message.media_links)
                    .selectinload(MessageMediaLink.media_asset),
                    selectinload(DeliveryQueue.message).selectinload(Message.media_asset),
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

            if queue_item.status not in {"queued", "retrying"}:
                logger.warning(
                    "delivery_queue_item_unexpected_status",
                    queue_item_primary_key=queue_item_primary_key,
                    status=queue_item.status,
                )
                return

            queue_item.status = "processing"
            queue_item.attempts += 1
            await session.flush()

            chat: Chat = queue_item.chat
            message: Message = queue_item.message

            if not chat.is_active:
                queue_item.status = "failed"
                queue_item.last_error = "Chat is inactive"
                _add_broadcast_log(session, message=message, chat=chat, sent=0, failed=1)
                await session.commit()
                return

            client = MaxApiClient(
                base_url=settings.max_api_base_url,
                token=settings.max_token,
                timeout=settings.max_request_timeout,
            )
            redis = Redis.from_url(settings.redis_url, decode_responses=False)
            try:
                await _send_message_via_max(client, message, chat, redis)
                queue_item.status = "sent"
                queue_item.delivered_at = datetime.now(timezone.utc)
                queue_item.last_error = None
                _add_broadcast_log(session, message=message, chat=chat, sent=1, failed=0)
                await session.commit()
            except httpx.HTTPError as exc:
                error_text = format_delivery_http_error(exc)
                queue_item.last_error = error_text
                if _is_retryable_delivery_error(exc):
                    queue_item.status = "retrying"
                    await session.commit()
                    raise
                queue_item.status = "failed"
                _add_broadcast_log(session, message=message, chat=chat, sent=0, failed=1)
                await session.commit()
            finally:
                await redis.aclose()
                await client.aclose()
    finally:
        await engine.dispose()


@celery_app.task(
    bind=True,
    name="app.worker.tasks.send_delivery_queue_item",
    max_retries=settings.delivery_max_retries,
)
def send_delivery_queue_item(self, queue_item_primary_key: int) -> None:
    """
    Отправка одной доставки с retry (exponential backoff + jitter в Celery).

    При исчерпании попыток последний HTTPError пробрасывается в лог Celery;
    запись остаётся в status=retrying или failed в зависимости от _send_delivery_queue_item.
    """
    try:
        asyncio.run(_send_delivery_queue_item(queue_item_primary_key))
    except httpx.HTTPError as exc:
        if _is_retryable_delivery_error(exc) and self.request.retries < self.max_retries:
            countdown = _celery_retry_countdown(exc, self.request.retries)
            raise self.retry(exc=exc, countdown=countdown) from exc
        asyncio.run(_mark_delivery_failed_final(queue_item_primary_key, str(exc)))
        logger.error(
            "delivery_queue_item_failed_final",
            queue_item_primary_key=queue_item_primary_key,
            error=str(exc),
        )
        raise
