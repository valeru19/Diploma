import importlib
from typing import Any

from app.utils.logger import get_logger

logger = get_logger(__name__)


async def run_long_polling(token: str) -> None:
    """
    Запускает long polling для входящих событий MAX.

    Использует библиотеку maxapi-sdk (модуль `maxapi`). Если зависимость
    не установлена, раннер завершится с понятным сообщением в логах.
    """
    try:
        # maxapi: динамический импорт optional-зависимости maxapi-sdk.
        maxapi = importlib.import_module("maxapi")
    except ImportError:
        logger.error(
            "long_polling_dependency_missing",
            hint="Добавьте зависимость через Poetry: poetry add maxapi-sdk",
        )
        return

    # bot: экземпляр SDK-клиента с MAX_TOKEN.
    bot: Any = maxapi.Bot(token=token)
    # dispatcher: роутер входящих событий long polling.
    dispatcher: Any = maxapi.Dispatcher()

    @dispatcher.message_created()
    async def on_message(event: Any) -> None:
        """
        Базовый обработчик входящих сообщений.

        Логика API-управления останется в FastAPI, а здесь пока фиксируем факт
        входящего события и оставляем точку расширения под будущие сценарии.
        """
        logger.info("max_incoming_message_received")
        # Пример безопасного поведения по умолчанию: без автоответа в чат.
        # В будущем здесь можно положить событие в очередь Celery.
        # event: объект входящего события; пока только фиксируем сам факт получения.
        _ = event

    logger.info("long_polling_started")
    try:
        await dispatcher.start_polling(bot)
    finally:
        await bot.aclose()
        logger.info("long_polling_stopped")
