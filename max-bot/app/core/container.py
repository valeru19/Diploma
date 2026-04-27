from collections.abc import AsyncIterator

from dishka import Provider, Scope, make_async_container, provide
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from app.bot.client import MaxApiClient
from app.config import Settings
from app.repositories.broadcast_repository import BroadcastRepository
from app.services.broadcast_service import BroadcastService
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
    def provide_engine(self, settings: Settings) -> AsyncEngine:
        """PostgreSQL engine живет на уровне приложения и переиспользует пул соединений."""

        return create_async_engine(settings.database_url, pool_pre_ping=True)

    @provide(scope=Scope.APP)
    def provide_session_maker(self, engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
        """Фабрика сессий отделяет долгоживущий engine от request-scoped транзакций."""

        return async_sessionmaker(engine, expire_on_commit=False)

    @provide(scope=Scope.REQUEST)
    async def provide_session(self, maker: async_sessionmaker[AsyncSession]) -> AsyncIterator[AsyncSession]:
        """Сессия БД создается на один logical request и закрывается автоматически."""

        async with maker() as session:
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
    def provide_broadcast_repository(self, session: AsyncSession) -> BroadcastRepository:
        """Repository-нода изолирует SQLAlchemy ORM от сервисного слоя."""

        return BroadcastRepository(session=session)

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
        repository: BroadcastRepository,
    ) -> BroadcastService:
        """Use-case стартовой отправки собирается из MAX-клиента, лимитера и журнала БД."""

        return BroadcastService(
            client=client,
            limiter=limiter,
            repository=repository,
        )


def create_container():
    """Создает корневой async DI-контейнер приложения."""

    return make_async_container(AppProvider())
