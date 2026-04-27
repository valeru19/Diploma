from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.bot.client import MaxApiClient
from app.config import Settings
from app.core.container import create_container
from app.db.base import Base
from app.services.broadcast_service import BroadcastService
from app.utils.logger import get_logger, setup_logging

# `main.py` остается тонким composition root для runtime-слоя.
# Здесь не должно быть бизнес-логики: только запуск контейнера,
# подготовка инфраструктуры и вызов единственного стартового use-case.
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Стартовая нода приложения.

    FastAPI вызывает этот контекст один раз при запуске контейнера. Внутри мы:
    1. создаем Dishka-контейнер и кладем его в `app.state`;
    2. читаем настройки и настраиваем логирование;
    3. создаем/актуализируем таблицы PostgreSQL;
    4. выполняем минимальный функционал бота: отправку стартового сообщения
       во все беседы, куда добавлен бот.
    """

    container = create_container()
    app.state.container = container

    settings = await container.get(Settings)
    setup_logging(settings.log_level)
    engine = await container.get(AsyncEngine)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        # В dev-среде таблица могла быть создана до перехода на BIGINT.
        # Держим этот idempotent-like шаг до появления нормальных Alembic-миграций.
        await conn.execute(text("ALTER TABLE broadcast_logs ALTER COLUMN initiated_by TYPE BIGINT"))
        await conn.execute(text("ALTER TABLE broadcast_logs ALTER COLUMN chat_id TYPE BIGINT"))

    async with container() as request_container:
        # Request scope нужен даже для стартовой задачи, потому что repository
        # использует короткоживущую SQLAlchemy-сессию.
        service = await request_container.get(BroadcastService)
        result = await service.broadcast_startup_message(text=settings.startup_broadcast_text)
        logger.info("startup_broadcast_completed", sent=result.sent, failed=result.failed)

    yield

    # Закрываем долгоживущие ресурсы приложения явно, чтобы контейнер
    # корректно освобождал HTTP-соединения и DI-managed зависимости.
    client = await container.get(MaxApiClient)
    await client.aclose()
    await container.close()


app = FastAPI(title="MAX Broadcast Bot", version="2.0.0", lifespan=lifespan)


@app.get("/health")
async def health() -> dict:
    """Health-check для Docker и внешнего мониторинга runtime-контейнера."""

    return {"status": "ok"}
