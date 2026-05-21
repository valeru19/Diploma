"""
Очередь доставки: немедленная отправка, планирование, отмена, статус и списки.

Защита: protected_router в registry.py.
"""

from __future__ import annotations

from typing import Annotated, Literal

from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, Body, Path, Query, Request

from app.api.dto.delivery import (
    DeliveryCreateRequestDTO,
    DeliveryCreateResultDTO,
    DeliveryQueueItemDTO,
    DeliveryQueuePageDTO,
)
from app.api.rate_limiter import limiter, settings
from app.api.services.delivery_service import DeliveryService

router = APIRouter(
    prefix="/deliveries",
    tags=["deliveries"],
    route_class=DishkaRoute,
)


@router.post("/send-now", response_model=DeliveryCreateResultDTO)
@limiter.limit(settings.api_rate_limit_write)
async def create_delivery_immediate(
    request: Request,
    payload: Annotated[DeliveryCreateRequestDTO, Body()],
    service: FromDishka[DeliveryService],
) -> DeliveryCreateResultDTO:
    """Постановка сообщения в очередь на немедленную отправку."""
    _ = request
    return await service.create_immediate_deliveries(
        message_primary_key=payload.message_primary_key,
        chat_ids=payload.chat_ids,
        source=payload.source,
    )


@router.post("/schedule", response_model=DeliveryCreateResultDTO)
@limiter.limit(settings.api_rate_limit_write)
async def create_delivery_scheduled(
    request: Request,
    payload: Annotated[DeliveryCreateRequestDTO, Body()],
    service: FromDishka[DeliveryService],
) -> DeliveryCreateResultDTO:
    """Планирование отправки сообщения в указанные чаты на будущее время."""
    _ = request
    return await service.create_scheduled_deliveries(
        message_primary_key=payload.message_primary_key,
        chat_ids=payload.chat_ids,
        source=payload.source,
        scheduled_at=payload.scheduled_at,
    )


@router.post(
    "/{queue_item_primary_key}/cancel",
    response_model=DeliveryQueueItemDTO,
)
@limiter.limit(settings.api_rate_limit_write)
async def cancel_delivery_queue_item(
    request: Request,
    queue_item_primary_key: Annotated[int, Path(gt=0, description="Внутренний ключ элемента очереди")],
    service: FromDishka[DeliveryService],
) -> DeliveryQueueItemDTO:
    """Отмена элемента очереди доставки, если отправка ещё не завершена."""
    _ = request
    return await service.cancel_delivery_queue_item(queue_item_primary_key)


@router.get(
    "/{queue_item_primary_key}",
    response_model=DeliveryQueueItemDTO,
)
@limiter.limit(settings.api_rate_limit_read)
async def get_delivery_queue_item(
    request: Request,
    queue_item_primary_key: Annotated[int, Path(gt=0, description="Внутренний ключ элемента очереди")],
    service: FromDishka[DeliveryService],
) -> DeliveryQueueItemDTO:
    """Статус одного элемента очереди доставки."""
    _ = request
    return await service.get_delivery_queue_item(queue_item_primary_key)


@router.get("", response_model=DeliveryQueuePageDTO)
@limiter.limit(settings.api_rate_limit_read)
async def list_delivery_queue(
    request: Request,
    service: FromDishka[DeliveryService],
    skip: Annotated[int, Query(ge=0, description="Число пропускаемых записей")] = 0,
    limit: Annotated[int, Query(ge=1, le=100, description="Размер страницы")] = 100,
    scope: Annotated[
        Literal["queue", "history"],
        Query(description="queue — активная очередь; history — журнал из broadcast_logs"),
    ] = "queue",
) -> DeliveryQueuePageDTO:
    """Постраничный список очереди доставки."""
    _ = request
    return await service.list_delivery_queue_page(skip=skip, limit=limit, scope=scope)
