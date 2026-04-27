import re
from datetime import datetime

from sqlalchemy import DateTime, func
from sqlalchemy.orm import DeclarativeBase, Mapped, declared_attr, mapped_column


class Base(DeclarativeBase):
    """
    Корневой базовый класс для всех ORM-моделей проекта.

    Все таблицы БД описываются через наследование от этого класса.
    Base выполняет три задачи:
      1. Автоматически генерирует имя таблицы из имени класса (snake_case + plural).
      2. Добавляет каждой таблице стандартный первичный ключ `id`.
      3. Добавляет временны́е метки `created_at` и `updated_at` — их не нужно
         объявлять в каждой модели вручную.

    Пример: класс `BroadcastLog` автоматически получит таблицу `broadcast_logs`,
    поле `id`, `created_at`, `updated_at` — без единой строки в самом классе.
    """

    # __abstract__ = True сообщает SQLAlchemy, что Base — не таблица,
    # а только шаблон. Таблицы создаются только для классов-наследников.
    __abstract__ = True

    @declared_attr.directive
    def __tablename__(cls) -> str:
        """
        Автоматически строит имя таблицы из имени класса.

        Алгоритм:
          1. CamelCase → snake_case: `BroadcastLog` → `broadcast_log`
          2. Добавляет множественное число:
             - слова на -y → -ies: `Category` → `categories`
             - слова на -analysis → -analyses: `Analysis` → `analyses`
             - остальные → просто +s: `broadcast_log` → `broadcast_logs`

        @declared_attr.directive означает, что атрибут вычисляется один раз
        на уровне класса при его объявлении, а не на уровне экземпляра.
        """
        # re.sub вставляет подчёркивание перед каждой заглавной буквой,
        # кроме самой первой: "BroadcastLog" → "Broadcast_Log" → "broadcast_log"
        table_name = re.sub(r"(?<!^)(?=[A-Z])", "_", cls.__name__).lower()

        # Специальный случай: слова на -analysis → -analyses
        if table_name.endswith("analysis"):
            return f"{table_name[:-2]}es"

        # Специальный случай: слова на -y → -ies (category → categories)
        if table_name.endswith("y"):
            return f"{table_name[:-1]}ies"

        # Общий случай: просто добавляем -s
        return f"{table_name}s"

    # Единый первичный ключ для всех таблиц.
    # sort_order=-10 гарантирует, что это поле будет первым в DDL-схеме таблицы,
    # независимо от порядка объявления остальных полей в модели.
    primary_key: Mapped[int] = mapped_column(
        primary_key=True,
        autoincrement=True,
        sort_order=-10,
    )

    # server_default=func.now() — значение проставляет сама БД в момент INSERT,
    # а не Python. Это важно: если несколько воркеров пишут одновременно,
    # время будет консистентным по часам сервера БД, а не по часам приложения.
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # onupdate=func.now() — БД автоматически обновляет это поле при каждом UPDATE.
    # Код приложения не должен думать об этом поле — оно всегда актуально.
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )