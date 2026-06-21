from collections.abc import AsyncIterator

from dishka import Provider, Scope, make_async_container, provide
from dishka.integrations.fastapi import FastapiProvider
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.bot.client import MaxApiClient
from app.core.config import Settings
from app.core.database import get_session
from app.core.db_helper import db_helper
from app.core.jwt_token_service import JwtTokenService
from app.core.password_attempt_guard import PasswordAttemptGuard
from app.core.token_revocation_store import TokenRevocationStore
from app.api.services.auth_service import AuthService
from app.api.services.broadcast_service import BroadcastService
from app.api.services.certificate_catalog_service import CertificateCatalogService
from app.api.services.certificate_request_service import CertificateRequestService
from app.api.services.chat_service import ChatService
from app.api.services.delivery_service import DeliveryService
from app.api.services.message_service import MessageService
from app.api.services.student_auth_service import StudentAuthService
from app.api.services.student_info_service import StudentInfoService
from app.repositories.broadcast_repository import BroadcastRepository
from app.repositories.certificate_request_event_repository import CertificateRequestEventRepository
from app.repositories.certificate_request_repository import CertificateRequestRepository
from app.repositories.certificate_type_repository import CertificateTypeRepository
from app.repositories.chat_repository import ChatRepository
from app.repositories.delivery_queue_repository import DeliveryQueueRepository
from app.repositories.media_asset_repository import MediaAssetRepository
from app.repositories.message_media_link_repository import MessageMediaLinkRepository
from app.repositories.message_repository import MessageRepository
from app.repositories.student_info_block_repository import StudentInfoBlockRepository
from app.repositories.student_roster_repository import StudentRosterRepository
from app.api.services.media_service import MediaService
from app.repositories.auth_user_cache_repository import AuthUserCacheRepository
from app.repositories.user_repository import UserRepository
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
        """Возвращает Settings (тип: pydantic BaseSettings) в Scope.APP."""

        return Settings()  # pyright: ignore[reportCallIssue]

    @provide(scope=Scope.APP)
    def provide_engine(self) -> AsyncEngine:
        """Возвращает AsyncEngine для PostgreSQL, общий для всего приложения."""

        return db_helper.engine

    @provide(scope=Scope.REQUEST)
    async def provide_session(self) -> AsyncIterator[AsyncSession]:
        """Yield AsyncSession (Scope.REQUEST) для репозиториев и сервисов."""

        async for session in get_session():
            yield session

    @provide(scope=Scope.APP)
    def provide_redis(self, settings: Settings) -> Redis:
        """Создает Redis-клиент из settings.redis_url."""

        return Redis.from_url(settings.redis_url, decode_responses=False)

    @provide(scope=Scope.REQUEST)
    def provide_broadcast_repository(self) -> BroadcastRepository:
        """Репозиторий таблицы BroadcastLog."""

        return BroadcastRepository()

    @provide(scope=Scope.REQUEST)
    def provide_chat_repository(self) -> ChatRepository:
        return ChatRepository()

    @provide(scope=Scope.REQUEST)
    def provide_message_repository(self) -> MessageRepository:
        return MessageRepository()

    @provide(scope=Scope.REQUEST)
    def provide_message_media_link_repository(self) -> MessageMediaLinkRepository:
        return MessageMediaLinkRepository()

    @provide(scope=Scope.REQUEST)
    def provide_media_asset_repository(self) -> MediaAssetRepository:
        return MediaAssetRepository()

    @provide(scope=Scope.REQUEST)
    def provide_delivery_queue_repository(self) -> DeliveryQueueRepository:
        return DeliveryQueueRepository()

    @provide(scope=Scope.REQUEST)
    def provide_user_repository(self) -> UserRepository:
        return UserRepository()

    @provide(scope=Scope.REQUEST)
    def provide_student_roster_repository(self) -> StudentRosterRepository:
        return StudentRosterRepository()

    @provide(scope=Scope.REQUEST)
    def provide_certificate_type_repository(self) -> CertificateTypeRepository:
        return CertificateTypeRepository()

    @provide(scope=Scope.REQUEST)
    def provide_certificate_request_repository(self) -> CertificateRequestRepository:
        return CertificateRequestRepository()

    @provide(scope=Scope.REQUEST)
    def provide_certificate_request_event_repository(self) -> CertificateRequestEventRepository:
        return CertificateRequestEventRepository()

    @provide(scope=Scope.REQUEST)
    def provide_student_info_block_repository(self) -> StudentInfoBlockRepository:
        return StudentInfoBlockRepository()

    @provide(scope=Scope.APP)
    def provide_max_client(self, settings: Settings) -> MaxApiClient:
        """HTTP-клиент MAX API с base_url/token/timeout из настроек."""

        return MaxApiClient(
            base_url=settings.max_api_base_url,
            token=settings.max_token,
            timeout=settings.max_request_timeout,
        )

    @provide(scope=Scope.APP)
    def provide_rate_limiter(self, settings: Settings) -> SimpleRateLimiter:
        """Ограничитель RPS для исходящих вызовов MAX API."""

        return SimpleRateLimiter(settings.max_broadcast_rps)

    @provide(scope=Scope.APP)
    def provide_jwt_token_service(self, settings: Settings) -> JwtTokenService:
        """Выпуск и проверка access JWT (PyJWT, iss/aud/iat/nbf/exp, jti)."""

        return JwtTokenService(settings)

    @provide(scope=Scope.APP)
    def provide_token_revocation_store(self, redis: Redis) -> TokenRevocationStore:
        """Redis denylist отозванных jti."""

        return TokenRevocationStore(redis)

    @provide(scope=Scope.APP)
    def provide_password_attempt_guard(self, redis: Redis, settings: Settings) -> PasswordAttemptGuard:
        """Лимиты попыток пароля деканата (Redis, без блокировки в БД)."""

        return PasswordAttemptGuard(redis=redis, settings=settings)

    @provide(scope=Scope.APP)
    def provide_auth_user_cache_repository(self, redis: Redis, settings: Settings) -> AuthUserCacheRepository:
        """Кэш User для fast path в get_current_user."""

        ttl = max(settings.jwt_access_token_ttl_minutes * 60, 300)
        return AuthUserCacheRepository(redis, ttl_seconds=min(ttl, 3600))

    @provide(scope=Scope.REQUEST)
    def provide_broadcast_service(
        self,
        client: MaxApiClient,
        limiter: SimpleRateLimiter,
        session: AsyncSession,
        repository: BroadcastRepository,
    ) -> BroadcastService:
        """Собирает BroadcastService и передает зависимости по типам."""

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
        broadcast_repository: BroadcastRepository,
        settings: Settings,
    ) -> DeliveryService:
        """Собирает DeliveryService для API-операций очереди доставки."""
        return DeliveryService(
            session=session,
            chat_repository=chat_repository,
            message_repository=message_repository,
            delivery_queue_repository=delivery_queue_repository,
            broadcast_repository=broadcast_repository,
            settings=settings,
        )

    @provide(scope=Scope.REQUEST)
    def provide_chat_service(
        self,
        session: AsyncSession,
        chat_repository: ChatRepository,
        delivery_queue_repository: DeliveryQueueRepository,
        max_client: MaxApiClient,
    ) -> ChatService:
        return ChatService(
            session=session,
            chat_repository=chat_repository,
            delivery_queue_repository=delivery_queue_repository,
            max_client=max_client,
        )

    @provide(scope=Scope.REQUEST)
    def provide_message_service(
        self,
        session: AsyncSession,
        message_repository: MessageRepository,
        message_media_link_repository: MessageMediaLinkRepository,
        user_repository: UserRepository,
        delivery_queue_repository: DeliveryQueueRepository,
        broadcast_repository: BroadcastRepository,
        media_asset_repository: MediaAssetRepository,
        settings: Settings,
    ) -> MessageService:
        return MessageService(
            session=session,
            message_repository=message_repository,
            message_media_link_repository=message_media_link_repository,
            user_repository=user_repository,
            delivery_queue_repository=delivery_queue_repository,
            broadcast_repository=broadcast_repository,
            media_asset_repository=media_asset_repository,
            settings=settings,
        )

    @provide(scope=Scope.REQUEST)
    def provide_media_service(
        self,
        session: AsyncSession,
        settings: Settings,
        media_asset_repository: MediaAssetRepository,
    ) -> MediaService:
        return MediaService(
            session=session,
            settings=settings,
            media_repository=media_asset_repository,
        )

    @provide(scope=Scope.REQUEST)
    def provide_auth_service(
        self,
        session: AsyncSession,
        user_repository: UserRepository,
        settings: Settings,
        jwt_token_service: JwtTokenService,
        token_revocation_store: TokenRevocationStore,
        password_attempt_guard: PasswordAttemptGuard,
        auth_user_cache_repository: AuthUserCacheRepository,
        student_roster_repository: StudentRosterRepository,
    ) -> AuthService:
        return AuthService(
            session=session,
            user_repository=user_repository,
            settings=settings,
            jwt_token_service=jwt_token_service,
            token_revocation_store=token_revocation_store,
            password_attempt_guard=password_attempt_guard,
            auth_user_cache_repository=auth_user_cache_repository,
            student_roster_repository=student_roster_repository,
        )

    @provide(scope=Scope.REQUEST)
    def provide_student_auth_service(
        self,
        session: AsyncSession,
        user_repository: UserRepository,
        student_roster_repository: StudentRosterRepository,
        settings: Settings,
        jwt_token_service: JwtTokenService,
    ) -> StudentAuthService:
        return StudentAuthService(
            session=session,
            user_repository=user_repository,
            student_roster_repository=student_roster_repository,
            settings=settings,
            jwt_token_service=jwt_token_service,
        )

    @provide(scope=Scope.REQUEST)
    def provide_certificate_catalog_service(
        self,
        session: AsyncSession,
        certificate_type_repository: CertificateTypeRepository,
        student_roster_repository: StudentRosterRepository,
    ) -> CertificateCatalogService:
        return CertificateCatalogService(
            session=session,
            certificate_type_repository=certificate_type_repository,
            student_roster_repository=student_roster_repository,
        )

    @provide(scope=Scope.REQUEST)
    def provide_certificate_request_service(
        self,
        session: AsyncSession,
        certificate_request_repository: CertificateRequestRepository,
        certificate_request_event_repository: CertificateRequestEventRepository,
        certificate_type_repository: CertificateTypeRepository,
        student_roster_repository: StudentRosterRepository,
    ) -> CertificateRequestService:
        return CertificateRequestService(
            session=session,
            certificate_request_repository=certificate_request_repository,
            certificate_request_event_repository=certificate_request_event_repository,
            certificate_type_repository=certificate_type_repository,
            student_roster_repository=student_roster_repository,
        )

    @provide(scope=Scope.REQUEST)
    def provide_student_info_service(
        self,
        session: AsyncSession,
        student_roster_repository: StudentRosterRepository,
        student_info_block_repository: StudentInfoBlockRepository,
    ) -> StudentInfoService:
        return StudentInfoService(
            session=session,
            student_roster_repository=student_roster_repository,
            student_info_block_repository=student_info_block_repository,
        )


def create_container():
    """Создает корневой async DI-контейнер приложения."""

    return make_async_container(AppProvider(), FastapiProvider())
