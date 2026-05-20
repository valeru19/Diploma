"""
Очередь доставки: немедленная отправка, планирование, отмена, статус и списки.

Защита: AUTH_REQUIRED в main.py.
"""

from __future__ import annotations

from typing import Annotated, Literal

from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, Body, HTTPException, Path, Query, Request, status

from app.api.dto.delivery import (
    DeliveryCreateRequestDTO,
    DeliveryCreateResultDTO,
    DeliveryQueueItemDTO,
    DeliveryQueuePageDTO,
)
from app.api.rate_limiter import limiter, settings
from app.api.services.delivery_service import DeliveryService
from app.core.exceptions import NotFoundException, ValidationException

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
    """
    Постановка сообщения в очередь на немедленную отправку.

    Параметры:
    - **request** (Request): HTTP-запрос (требуется для rate limiter).
    - **payload** (DeliveryCreateRequestDTO): Идентификатор сообщения и целевые чаты.
    - **service** (DeliveryService): Сервис очереди доставки из DI.

    Возвращает:
    - **DeliveryCreateResultDTO**: Результат постановки в очередь (ключи элементов и время).
    """
    _ = request
    try:
        return await service.create_immediate_deliveries(
            message_primary_key=payload.message_primary_key,
            chat_ids=payload.chat_ids,
            source=payload.source,
        )
    except NotFoundException as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Сообщение не найдено") from exc


@router.post("/schedule", response_model=DeliveryCreateResultDTO)
@limiter.limit(settings.api_rate_limit_write)
async def create_delivery_scheduled(
    request: Request,
    payload: Annotated[DeliveryCreateRequestDTO, Body()],
    service: FromDishka[DeliveryService],
) -> DeliveryCreateResultDTO:
    """
    Планирование отправки сообщения в указанные чаты на будущее время.

    Параметры:
    - **request** (Request): HTTP-запрос (требуется для rate limiter).
    - **payload** (DeliveryCreateRequestDTO): Данные доставки, включая scheduled_at.
    - **service** (DeliveryService): Сервис очереди доставки из DI.

    Возвращает:
    - **DeliveryCreateResultDTO**: Результат постановки в очередь (ключи элементов и время).
    """
    _ = request
    try:
        return await service.create_scheduled_deliveries(
            message_primary_key=payload.message_primary_key,
            chat_ids=payload.chat_ids,
            source=payload.source,
            scheduled_at=payload.scheduled_at,
        )
    except NotFoundException as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Сообщение не найдено") from exc
    except ValidationException as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=exc.detail) from exc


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
    """
    Отмена элемента очереди доставки, если отправка ещё не завершена.

    Параметры:
    - **request** (Request): HTTP-запрос (требуется для rate limiter).
    - **queue_item_primary_key** (int): Внутренний ключ строки DeliveryQueue.
    - **service** (DeliveryService): Сервис очереди доставки из DI.

    Возвращает:
    - **DeliveryQueueItemDTO**: Актуальное состояние элемента после отмены.
    """
    _ = request
    try:
        return await service.cancel_delivery_queue_item(queue_item_primary_key)
    except NotFoundException as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Элемент очереди не найден") from exc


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
    """
    Получение статуса одного элемента очереди доставки.

    Параметры:
    - **request** (Request): HTTP-запрос (требуется для rate limiter).
    - **queue_item_primary_key** (int): Внутренний ключ строки DeliveryQueue.
    - **service** (DeliveryService): Сервис очереди доставки из DI.

    Возвращает:
    - **DeliveryQueueItemDTO**: Состояние элемента (статус, попытки, ошибка).
    """
    _ = request
    try:
        return await service.get_delivery_queue_item(queue_item_primary_key)
    except NotFoundException as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Элемент очереди не найден") from exc


@router.get("", response_model=DeliveryQueuePageDTO)
@limiter.limit(settings.api_rate_limit_read)
async def list_delivery_queue(
    request: Request,
    service: FromDishka[DeliveryService],
    skip: Annotated[int, Query(ge=0, description="Число пропускаемых записей")] = 0,
    limit: Annotated[int, Query(ge=1, le=100, description="Размер страницы")] = 100,
    scope: Annotated[
        Literal["queue", "history"],
        Query(description="queue — активная очередь; history — завершённые отправки"),
    ] = "queue",
) -> DeliveryQueuePageDTO:
    """
    Постраничный список очереди доставки.

    Параметры:
    - **request** (Request): HTTP-запрос (требуется для rate limiter).
    - **service** (DeliveryService): Сервис очереди доставки из DI.
    - **skip** (int): Количество пропускаемых записей.
    - **limit** (int): Максимум записей на странице (1–100).

    Возвращает:
    - **DeliveryQueuePageDTO**: Список элементов и общее количество записей.
    """
    _ = request
    return await service.list_delivery_queue_page(skip=skip, limit=limit, scope=scope)
