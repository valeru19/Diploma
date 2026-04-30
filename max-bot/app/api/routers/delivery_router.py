from datetime import datetime, timezone

from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, HTTPException, Request, status

from app.api.dto.delivery import DeliveryCreateRequestDTO, DeliveryCreateResultDTO, DeliveryQueueItemDTO
from app.api.rate_limiter import limiter, settings
from app.api.services.delivery_service import DeliveryService
from app.core.exceptions import NotFoundException

router = APIRouter(
    prefix="/deliveries",
    tags=["deliveries"],
    route_class=DishkaRoute,
)


@router.post("/send-now", response_model=DeliveryCreateResultDTO)
@limiter.limit(settings.api_rate_limit_write)
async def send_now(
    request: Request,
    payload: DeliveryCreateRequestDTO,
    service: FromDishka[DeliveryService],
) -> DeliveryCreateResultDTO:
    _ = request
    return await service.send_now(
        text=payload.text,
        chat_ids=payload.chat_ids,
        author_primary_key=payload.author_primary_key,
        media_payload=payload.media_payload,
        source=payload.source,
    )


@router.post("/schedule", response_model=DeliveryCreateResultDTO)
@limiter.limit(settings.api_rate_limit_write)
async def schedule_delivery(
    request: Request,
    payload: DeliveryCreateRequestDTO,
    service: FromDishka[DeliveryService],
) -> DeliveryCreateResultDTO:
    _ = request
    scheduled_at = payload.scheduled_at
    if scheduled_at is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="scheduled_at is required for /deliveries/schedule",
        )
    normalized_scheduled_at = scheduled_at if scheduled_at.tzinfo else scheduled_at.replace(tzinfo=timezone.utc)
    if normalized_scheduled_at <= datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="scheduled_at must be in the future",
        )

    return await service.schedule(
        text=payload.text,
        chat_ids=payload.chat_ids,
        author_primary_key=payload.author_primary_key,
        media_payload=payload.media_payload,
        source=payload.source,
        scheduled_at=normalized_scheduled_at,
    )


@router.post("/{queue_item_primary_key}/cancel", response_model=DeliveryQueueItemDTO)
@limiter.limit(settings.api_rate_limit_write)
async def cancel_delivery(
    request: Request,
    queue_item_primary_key: int,
    service: FromDishka[DeliveryService],
) -> DeliveryQueueItemDTO:
    _ = request
    try:
        return await service.cancel(queue_item_primary_key)
    except NotFoundException as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Queue item not found") from exc


@router.get("/{queue_item_primary_key}", response_model=DeliveryQueueItemDTO)
@limiter.limit(settings.api_rate_limit_read)
async def get_delivery_status(
    request: Request,
    queue_item_primary_key: int,
    service: FromDishka[DeliveryService],
) -> DeliveryQueueItemDTO:
    _ = request
    try:
        return await service.get_status(queue_item_primary_key)
    except NotFoundException as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Queue item not found") from exc
