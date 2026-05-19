"""
Доставка медиа в MAX: upload, ожидание готовности, отправка.

Правила MAX API (проверено):
- несколько image в одном POST /messages — OK;
- file (doc, txt, pdf…) — только одно вложение на сообщение;
- разные max_upload_type (image + file) — нельзя в одном сообщении.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import httpx
from redis.asyncio import Redis

from app.bot.client import MaxApiClient, max_api_error_detail
from app.core.config import Settings
from app.models.media_asset import MediaAsset

# Типы, где в одном сообщении можно передать несколько вложений одного типа.
_MAX_MULTI_ATTACHMENT_TYPES = frozenset({"image"})


def is_attachment_not_ready_error(exc: httpx.HTTPError) -> bool:
    """True, если MAX ещё не обработал вложение (можно повторить позже)."""
    if "attachment.not.ready" in str(exc):
        return True
    if isinstance(exc, httpx.HTTPStatusError) and exc.response is not None:
        if exc.response.status_code != 400:
            return False
        try:
            return exc.response.json().get("code") == "attachment.not.ready"
        except Exception:
            return False
    return False


def format_delivery_http_error(exc: httpx.HTTPError) -> str:
    """Человекочитаемая ошибка для delivery_queues.last_error."""
    if isinstance(exc, httpx.HTTPStatusError) and exc.response is not None:
        return max_api_error_detail(exc.response)[:1000]
    return str(exc)[:1000]


def post_upload_delay_seconds(settings: Settings, max_upload_type: str) -> float:
    """Пауза после upload в MAX перед POST /messages (сек)."""
    delays = {
        "image": settings.delivery_attachment_post_upload_delay_image,
        "file": settings.delivery_attachment_post_upload_delay_file,
        "audio": settings.delivery_attachment_post_upload_delay_audio,
        "video": settings.delivery_attachment_post_upload_delay_video,
    }
    return delays.get(max_upload_type, settings.delivery_attachment_post_upload_delay_file)


def group_assets_into_delivery_batches(
    assets: list[tuple[MediaAsset, Path]],
) -> list[list[tuple[MediaAsset, Path]]]:
    """
    Разбивает вложения на пакеты для POST /messages.

    - Все одного типа image → один пакет (одно сообщение MAX).
    - Все одного типа file/video/audio → по одному файлу на сообщение (лимит MAX).
    - Разные типы → каждое вложение отдельным сообщением (порядок sort_order сохраняется).
    """
    if not assets:
        return []
    if len(assets) == 1:
        return [assets]

    upload_types = {asset.max_upload_type for asset, _ in assets}
    if len(upload_types) == 1:
        only_type = next(iter(upload_types))
        if only_type in _MAX_MULTI_ATTACHMENT_TYPES:
            return [assets]
        return [[item] for item in assets]

    return [[item] for item in assets]


def _cache_key(media_asset_primary_key: int) -> str:
    return f"max_broadcast:max_attachment_token:{media_asset_primary_key}"


async def get_or_upload_max_attachment(
    client: MaxApiClient,
    redis: Redis | None,
    settings: Settings,
    *,
    asset: MediaAsset,
    file_path: Path,
) -> dict[str, Any]:
    """Возвращает attachment для POST /messages; token кэшируется в Redis."""
    key = _cache_key(asset.primary_key)
    if redis is not None:
        cached = await redis.get(key)
        if cached:
            return json.loads(cached)

    upload_timeout = max(
        settings.max_request_timeout,
        settings.media_max_upload_timeout_seconds,
    )
    attachment = await client.upload_local_media_and_build_attachment(
        file_path=file_path,
        max_upload_type=asset.max_upload_type,
        upload_timeout=upload_timeout,
    )

    if redis is not None:
        await redis.set(
            key,
            json.dumps(attachment),
            ex=settings.media_max_attachment_token_cache_ttl,
        )
    return attachment


async def send_message_when_attachments_ready(
    client: MaxApiClient,
    settings: Settings,
    *,
    chat_id: int,
    text: str,
    attachments: list[dict[str, Any]],
) -> dict[str, Any]:
    """POST /messages с повторами при attachment.not.ready."""
    last_exc: httpx.HTTPError | None = None
    delays = [0.0, *settings.delivery_attachment_send_retry_delays_list]
    if len(attachments) > 1:
        delays = [0.0, 3.0, 5.0, 10.0, 15.0, 25.0, *settings.delivery_attachment_send_retry_delays_list]

    for delay in delays:
        if delay > 0:
            await asyncio.sleep(delay)
        try:
            return await client.send_chat_message(
                chat_id=chat_id,
                text=text,
                attachments=attachments or None,
            )
        except httpx.HTTPError as exc:
            if not is_attachment_not_ready_error(exc):
                raise
            last_exc = exc

    if last_exc is not None:
        raise last_exc
    return await client.send_chat_message(chat_id=chat_id, text=text, attachments=attachments or None)


async def _deliver_attachment_batch(
    client: MaxApiClient,
    redis: Redis | None,
    settings: Settings,
    *,
    chat_id: int,
    text: str,
    batch: list[tuple[MediaAsset, Path]],
) -> None:
    """Загружает пакет вложений и отправляет одним сообщением MAX."""
    attachments: list[dict[str, Any]] = []
    max_delay = 0.0

    for asset, file_path in batch:
        attachment = await get_or_upload_max_attachment(
            client,
            redis,
            settings,
            asset=asset,
            file_path=file_path,
        )
        attachments.append(attachment)
        max_delay = max(
            max_delay,
            post_upload_delay_seconds(settings, asset.max_upload_type),
        )

    if max_delay > 0:
        await asyncio.sleep(max_delay)

    await send_message_when_attachments_ready(
        client,
        settings,
        chat_id=chat_id,
        text=text or " ",
        attachments=attachments,
    )


async def deliver_message_with_media_to_chat(
    client: MaxApiClient,
    redis: Redis | None,
    settings: Settings,
    *,
    chat_id: int,
    text: str,
    assets: list[tuple[MediaAsset, Path]],
) -> None:
    """
    Доставляет текст и вложения в чат MAX.

    Один формат (все фото) → одно сообщение; несколько doc/file → по одному на сообщение;
    разные форматы → каждое вложение отдельно. Текст только в первом сообщении цепочки.
    """
    body_text = text.strip()
    batches = group_assets_into_delivery_batches(assets)

    if not batches:
        await send_message_when_attachments_ready(
            client,
            settings,
            chat_id=chat_id,
            text=body_text or " ",
            attachments=[],
        )
        return

    for batch_index, batch in enumerate(batches):
        chunk_text = body_text if batch_index == 0 else " "
        await _deliver_attachment_batch(
            client,
            redis,
            settings,
            chat_id=chat_id,
            text=chunk_text,
            batch=batch,
        )
        if batch_index < len(batches) - 1:
            gap = settings.delivery_multi_message_gap_seconds
            if gap > 0:
                await asyncio.sleep(gap)
