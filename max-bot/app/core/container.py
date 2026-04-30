from collections.abc import AsyncIterator

from dishka import Provider, Scope, make_async_container, provide
from dishka.integrations.fastapi import FastapiProvider
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.bot.client import MaxApiClient
from app.core.config import Settings
from app.core.database import get_session
from app.core.db_helper import db_helper
from app.api.services.broadcast_service import BroadcastService
from app.api.services.delivery_service import DeliveryService
from app.repositories.broadcast_repository import BroadcastRepository
from app.repositories.chat_repository import ChatRepository
from app.repositories.delivery_queue_repository import DeliveryQueueRepository
from app.repositories.message_repository import MessageRepository
from app.utils.rate_limiter import SimpleRateLimiter


class AppProvider(Provider):
    """
    DI-нода приложения.

    В этом классе зафиксирована схема сборки приложения:
    инфраструктура (`Settings`, PostgreSQL, Redis, MAX API client) создается
    отдельно от use-case (`BroadcastService`). Так бизнес-логика не знает,
    как именно создаются подключения и внешние клиенты.
    """

    @provide(scope=Scope.APP)
    def provide_settings(self) -> Settings:
        """Конфигурация создается один раз на приложение из `.env` и переменных окружения."""

        return Settings()

    @provide(scope=Scope.APP)
    def provide_engine(self) -> AsyncEngine:
        """PostgreSQL engine создается в `app.core.db_helper` и переиспользует пул соединений."""

        return db_helper.engine

    @provide(scope=Scope.REQUEST)
    async def provide_session(self) -> AsyncIterator[AsyncSession]:
        """Сессия БД создается через `app.core.database.get_session()`."""

        async for session in get_session():
            yield session

    @provide(scope=Scope.APP)
    def provide_redis(self, settings: Settings) -> Redis:
        """
        Redis-нода инфраструктуры.

        В текущем минимальном функционале Redis не участвует, но он оставлен
        как часть согласованного стека под будущие state/cache/background-сценарии.
        """

        return Redis.from_url(settings.redis_url, decode_responses=False)

    @provide(scope=Scope.REQUEST)
    def provide_broadcast_repository(self) -> BroadcastRepository:
        """Репозиторий журнала рассылки на базе BaseRepository."""

        return BroadcastRepository()

    @provide(scope=Scope.REQUEST)
    def provide_chat_repository(self) -> ChatRepository:
        return ChatRepository()

    @provide(scope=Scope.REQUEST)
    def provide_message_repository(self) -> MessageRepository:
        return MessageRepository()

    @provide(scope=Scope.REQUEST)
    def provide_delivery_queue_repository(self) -> DeliveryQueueRepository:
        return DeliveryQueueRepository()

    @provide(scope=Scope.APP)
    def provide_max_client(self, settings: Settings) -> MaxApiClient:
        """MAX API adapter скрывает HTTP endpoint'ы, headers и формат запросов."""

        return MaxApiClient(
            base_url=settings.max_api_base_url,
            token=settings.max_token,
            timeout=settings.max_request_timeout,
        )

    @provide(scope=Scope.APP)
    def provide_rate_limiter(self, settings: Settings) -> SimpleRateLimiter:
        """Rate limiter защищает MAX API от серии слишком частых исходящих запросов."""

        return SimpleRateLimiter(settings.max_broadcast_rps)

    @provide(scope=Scope.REQUEST)
    def provide_broadcast_service(
        self,
        client: MaxApiClient,
        limiter: SimpleRateLimiter,
        session: AsyncSession,
        repository: BroadcastRepository,
    ) -> BroadcastService:
        """Use-case стартовой отправки собирается из MAX-клиента, лимитера и журнала БД."""

        return BroadcastService(
            client=client,
            limiter=limiter,
            session=session,
            repository=repository,
        )

    @provide(scope=Scope.REQUEST)
    def provide_delivery_service(
        self,
        session: AsyncSession,
        chat_repository: ChatRepository,
        message_repository: MessageRepository,
        delivery_queue_repository: DeliveryQueueRepository,
    ) -> DeliveryService:
        return DeliveryService(
            session=session,
            chat_repository=chat_repository,
            message_repository=message_repository,
            delivery_queue_repository=delivery_queue_repository,
        )


def create_container():
    """Создает корневой async DI-контейнер приложения."""

    return make_async_container(AppProvider(), FastapiProvider())
