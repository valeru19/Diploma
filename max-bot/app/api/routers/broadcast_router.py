from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, Request

from app.api.dto.broadcast import BroadcastResultDTO
from app.api.rate_limiter import limiter, settings
from app.api.services.broadcast_service import BroadcastService


# APIRouter — это группа эндпоинтов одного домена.
# prefix="/broadcast" означает, что все маршруты здесь будут начинаться
# с /broadcast. В main.py роутер подключается через app.include_router().
# tags=["broadcast"] группирует эндпоинты в Swagger UI (/docs).
# route_class=DishkaRoute — ключевая строка: подменяет стандартный
# FastAPI-роутер на Dishka-совместимый, который умеет инжектировать
# зависимости из DI-контейнера через аннотацию FromDishka[...].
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
    """
    HTTP-эндпоинт для ручного запуска стартовой рассылки.

    POST /broadcast/startup

    Зачем нужен, если рассылка и так запускается при старте приложения:
      - Позволяет повторить рассылку без перезапуска сервера.
      - Полезен при отладке и ручном тестировании.
      - В будущем можно добавить авторизацию (только для админов).

    FromDishka[BroadcastService] — это замена FastAPI Depends().
    Dishka сам найдёт BroadcastService в контейнере, создаст его
    со всеми зависимостями (client, limiter, repository) и передаст сюда.
    Роутер не знает, как создаётся сервис — это задача контейнера.

    response_model=BroadcastResultDTO говорит FastAPI:
      - сериализовать ответ в поля sent и failed
      - показать эту схему в Swagger UI
      - отфильтровать любые лишние поля из ответа сервиса
    """
    _ = request
    return await service.broadcast_startup_message(text="Ручной запуск рассылки.")