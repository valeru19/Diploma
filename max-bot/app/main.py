import asyncio
from contextlib import asynccontextmanager

from dishka.integrations.fastapi import setup_dishka
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.api.routers.broadcast_router import router as broadcast_router
from app.api.routers.chat_router import router as chat_router
from app.api.routers.delivery_router import router as delivery_router
from app.api.routers.message_router import router as message_router
from app.api.rate_limiter import configure_rate_limiter
from app.api.services.broadcast_service import BroadcastService
from app.bot.client import MaxApiClient
from app.core.config import Settings
from app.core.base import Base
from app.core.container import create_container
from app.bot.long_polling import run_long_polling
import app.models  # noqa: F401
from app.utils.logger import get_logger, setup_logging

# main.py: точка сборки runtime-слоя (инициализация и wiring, без доменной логики).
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

    # app.state.container: AsyncContainer, чтобы Dishka/FastAPI разделяли один DI-граф.
    app.state.container = container

    # settings: Settings из DI, источник env-конфигурации всего рантайма.
    settings = await container.get(Settings)
    setup_logging(settings.log_level)
    # polling_task: asyncio.Task | None, хранит фоновый long polling при включенном флаге.
    polling_task: asyncio.Task | None = None
    if settings.max_long_polling_enabled:
        polling_task = asyncio.create_task(run_long_polling(settings.max_token))

    # engine: AsyncEngine для DDL-инициализации схемы в lifespan.
    engine = await container.get(AsyncEngine)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        # Dev-совместимость схемы до внедрения Alembic.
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
        await conn.execute(text("ALTER TABLE broadcast_logs DROP COLUMN IF EXISTS text"))
        await conn.execute(text("ALTER TABLE messages DROP COLUMN IF EXISTS media_payload"))
        await conn.execute(text("ALTER TABLE broadcast_logs ADD COLUMN IF NOT EXISTS message_primary_key BIGINT"))
        await conn.execute(text("""
            DO $$
            BEGIN
                IF NOT EXISTS (
                    SELECT 1
                    FROM information_schema.table_constraints
                    WHERE constraint_name = 'broadcast_logs_message_primary_key_fkey'
                ) THEN
                    ALTER TABLE broadcast_logs
                    ADD CONSTRAINT broadcast_logs_message_primary_key_fkey
                    FOREIGN KEY (message_primary_key) REFERENCES messages(primary_key);
                END IF;
            END $$;
        """))
        await conn.execute(text("ALTER TABLE broadcast_logs ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT now()"))

    async with container() as request_container:
        # request_container: Scope.REQUEST, чтобы сервис получил request-scoped session.
        service = await request_container.get(BroadcastService)
        # result: BroadcastResultDTO c агрегатом отправки по всем чатам.
        result = await service.broadcast_startup_message(text=settings.startup_broadcast_text)
        logger.info("startup_broadcast_completed", sent=result.sent, failed=result.failed)

    yield

    # Явно закрываем фоновые/сетевые ресурсы перед остановкой процесса.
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
app.include_router(chat_router)
app.include_router(message_router)


@app.get("/health")
async def health() -> dict:
    """Health-check для Docker и внешнего мониторинга runtime-контейнера."""

    return {"status": "ok"}
