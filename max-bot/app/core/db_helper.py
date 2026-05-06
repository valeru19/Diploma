from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings

# settings: Settings, кэшированный конфиг из env.
settings = get_settings()


class DatabaseHelper:
    """Хранит AsyncEngine и session_factory для работы с PostgreSQL."""

    def __init__(self, url: str, echo: bool = False):
        """url: DSN БД, echo: логирование SQL-запросов."""
        # engine: AsyncEngine с проверкой соединения перед выдачей из пула.
        self.engine: AsyncEngine = create_async_engine(
            url, echo=echo, pool_pre_ping=True
        )

        # session_factory: создает AsyncSession; объекты не инвалидируются после commit.
        self.session_factory: async_sessionmaker[AsyncSession] = async_sessionmaker(
            self.engine,
            expire_on_commit=False,
        )


# db_helper: singleton инфраструктурного слоя для DI и worker-задач.
db_helper = DatabaseHelper(url=settings.database_url)