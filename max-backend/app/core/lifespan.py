import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.services.broadcast_service import BroadcastService
from app.bot.client import MaxApiClient
from app.bot.long_polling import run_long_polling
from app.core.config import Settings
from app.utils.logger import get_logger, setup_logging

logger = get_logger(__name__)


def build_lifespan(container):
    """Возвращает lifespan-хук с запуском и остановкой прикладных сервисов."""

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.container = container

        settings = await container.get(Settings)
        setup_logging(settings.log_level)

        polling_task: asyncio.Task | None = None
        if settings.max_long_polling_enabled:
            polling_task = asyncio.create_task(run_long_polling(settings.max_token))

        # В prod обычно STARTUP_BROADCAST_ENABLED=false — иначе каждый деплой шлёт текст во все чаты.
        if settings.startup_broadcast_enabled:
            async with container() as request_container:
                service = await request_container.get(BroadcastService)
                result = await service.broadcast_startup_message(text=settings.startup_broadcast_text)
                logger.info("startup_broadcast_completed", sent=result.sent, failed=result.failed)
        else:
            logger.info("startup_broadcast_skipped", reason="STARTUP_BROADCAST_ENABLED=false")

        yield

        if polling_task is not None:
            polling_task.cancel()
            try:
                await polling_task
            except asyncio.CancelledError:
                logger.info("long_polling_cancelled")

        client = await container.get(MaxApiClient)
        await client.aclose()
        await container.close()

    return lifespan
