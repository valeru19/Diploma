from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, Request

from app.api.dto.broadcast import BroadcastResultDTO
from app.api.rate_limiter import limiter, settings
from app.api.services.broadcast_service import BroadcastService


# Группа HTTP-эндпоинтов домена "broadcast".
router = APIRouter(
    prefix="/broadcast",
    tags=["broadcast"],
    route_class=DishkaRoute,
)


@router.post("/startup", response_model=BroadcastResultDTO)
@limiter.limit(settings.api_rate_limit_write)
async def trigger_startup_broadcast(
    request: Request,
    service: FromDishka[BroadcastService],
) -> BroadcastResultDTO:
    """Ручной запуск стартовой рассылки, возвращает sent/failed."""
    # request: Request нужен декоратору limiter для ключа клиента.
    _ = request
    # service: DI-инжектируемый BroadcastService, исполняет бизнес-логику.
    return await service.broadcast_startup_message(text="Ручной запуск рассылки.")