from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings

# Читаем конфиг один раз на старте модуля.
# get_settings() возвращает кэшированный объект (lru_cache),
# поэтому повторных чтений .env не происходит.
settings = get_settings()


class DatabaseHelper:
    """
    Инфраструктурный хелпер для управления подключением к PostgreSQL.

    Инкапсулирует два долгоживущих объекта SQLAlchemy:
      - engine: пул TCP-соединений к БД (живёт всё время работы приложения)
      - session_factory: фабрика сессий (шаблон для создания транзакций)

    Почему это отдельный класс, а не просто две переменные на уровне модуля:
    в тестах можно создать DatabaseHelper с тестовой БД и подменить db_helper,
    не трогая остальной код.
    """

    def __init__(self, url: str, echo: bool = False):
        """
        Создаёт engine и фабрику сессий.

        Args:
            url:  строка подключения вида
                  `postgresql+asyncpg://user:pass@host:port/db`
            echo: если True, SQLAlchemy будет печатать все SQL-запросы в лог.
                  Полезно при отладке, опасно в продакшне (утечка данных в логи).
        """

        # create_async_engine создаёт пул соединений.
        # pool_pre_ping=True — перед выдачей соединения из пула посылает
        # лёгкий SELECT 1. Защищает от "протухших" TCP-сессий после простоя
        # или перезапуска БД.
        self.engine: AsyncEngine = create_async_engine(
            url, echo=echo, pool_pre_ping=True
        )

        # async_sessionmaker — это фабрика, а не сама сессия.
        # Вызов session_factory() создаёт новую сессию (транзакцию).
        # expire_on_commit=False: после commit() ORM-объекты не инвалидируются.
        # Без этого флага в async-коде обращение к атрибутам после коммита
        # вызвало бы MissingGreenlet / DetachedInstanceError.
        self.session_factory: async_sessionmaker[AsyncSession] = async_sessionmaker(
            self.engine,
            expire_on_commit=False,
        )


# Синглтон-экземпляр на всё приложение.
# Создаётся один раз при импорте модуля.
# Используется в database.py для получения сессий,
# и может быть переопределён в тестах.
db_helper = DatabaseHelper(url=settings.database_url)