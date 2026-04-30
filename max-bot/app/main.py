import asyncio
from contextlib import asynccontextmanager

from dishka.integrations.fastapi import setup_dishka
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.api.routers.broadcast_router import router as broadcast_router
from app.api.routers.delivery_router import router as delivery_router
from app.api.rate_limiter import configure_rate_limiter
from app.api.services.broadcast_service import BroadcastService
from app.bot.client import MaxApiClient
from app.core.config import Settings
from app.core.base import Base
from app.core.container import create_container
from app.bot.long_polling import run_long_polling
import app.models  # noqa: F401
from app.utils.logger import get_logger, setup_logging

# `main.py` остается тонким composition root для runtime-слоя.
# Здесь не должно быть бизнес-логики: только запуск контейнера,
# подготовка инфраструктуры и вызов единственного стартового use-case.
logger = get_logger(__name__)
container = create_container()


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

    app.state.container = container

    settings = await container.get(Settings)
    setup_logging(settings.log_level)
    polling_task: asyncio.Task | None = None
    if settings.max_long_polling_enabled:
        polling_task = asyncio.create_task(run_long_polling(settings.max_token))

    engine = await container.get(AsyncEngine)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        # В dev-среде таблица могла быть создана до перехода на общий Base
        # с primary_key и BIGINT-полями. Держим эти шаги до появления Alembic.
        await conn.execute(text("""
            DO $$
            BEGIN
                IF EXISTS (
                    SELECT 1 FROM information_schema.columns
                    WHERE table_name = 'broadcast_logs' AND column_name = 'id'
                ) AND NOT EXISTS (
                    SELECT 1 FROM information_schema.columns
                    WHERE table_name = 'broadcast_logs' AND column_name = 'primary_key'
                ) THEN
                    ALTER TABLE broadcast_logs RENAME COLUMN id TO primary_key;
                END IF;
            END $$;
        """))
        await conn.execute(text("ALTER TABLE broadcast_logs ALTER COLUMN initiated_by TYPE BIGINT"))
        await conn.execute(text("ALTER TABLE broadcast_logs ALTER COLUMN chat_id TYPE BIGINT"))
        await conn.execute(text("ALTER TABLE broadcast_logs ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT now()"))

    async with container() as request_container:
        # Request scope нужен даже для стартовой задачи, потому что repository
        # использует короткоживущую SQLAlchemy-сессию.
        service = await request_container.get(BroadcastService)
        result = await service.broadcast_startup_message(text=settings.startup_broadcast_text)
        logger.info("startup_broadcast_completed", sent=result.sent, failed=result.failed)

    yield

    # Закрываем долгоживущие ресурсы приложения явно, чтобы контейнер
    # корректно освобождал HTTP-соединения и DI-managed зависимости.
    if polling_task is not None:
        polling_task.cancel()
        try:
            await polling_task
        except asyncio.CancelledError:
            logger.info("long_polling_cancelled")

    client = await container.get(MaxApiClient)
    await client.aclose()
    await container.close()


app = FastAPI(title="MAX Broadcast Bot", version="2.0.0", lifespan=lifespan)
configure_rate_limiter(app)
setup_dishka(container, app)
app.include_router(broadcast_router)
app.include_router(delivery_router)


@app.get("/health")
async def health() -> dict:
    """Health-check для Docker и внешнего мониторинга runtime-контейнера."""

    return {"status": "ok"}
