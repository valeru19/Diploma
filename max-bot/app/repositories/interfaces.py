from abc import ABC, abstractmethod
from typing import Any, Generic, TypeVar

T = TypeVar("T")


class IRepository(ABC, Generic[T]):
    """
    Абстрактный интерфейс репозитория.

    Определяет контракт — минимальный набор операций, который обязан
    реализовать любой репозиторий в системе.

    Generic[T] параметризует интерфейс типом модели. Это означает, что
    реализация `IRepository[BroadcastLog]` будет типизирована под конкретную
    ORM-модель, и IDE знает, что get_by_id вернёт BroadcastLog.

    Зачем отдельный файл, а не просто класс в base_repository.py:
      - Интерфейс — это контракт, он меняется крайне редко.
      - Реализация меняется чаще (новые методы, оптимизации).
      - Конкретные репозитории получают общую реализацию через интерфейс,
        а не наследуются напрямую от BaseRepository.
      - В тестах MockRepository может реализовать IRepository без БД.
    """

    @abstractmethod
    async def get_by_id(
        self,
        session: Any,
        primary_key: int,
        raise_if_not_found: bool = True,
    ) -> T | None:
        """Получить одну запись по первичному ключу."""
        ...

    @abstractmethod
    async def get_all(
        self,
        session: Any,
        relations: list[str] | None = None,
        order_by: str | None = None,
        order_desc: bool = False,
    ) -> list[T]:
        """Получить все записи таблицы."""
        ...

    @abstractmethod
    async def create(
        self,
        session: Any,
        **kwargs,
    ) -> T:
        """Создать новую запись."""
        ...

    @abstractmethod
    async def update(
        self,
        session: Any,
        primary_key: int,
        **kwargs,
    ) -> T | None:
        """Обновить существующую запись по первичному ключу."""
        ...

    @abstractmethod
    async def delete(
        self,
        session: Any,
        primary_key: int,
    ) -> bool:
        """Удалить запись. Возвращает True если запись найдена и удалена."""
        ...

    @abstractmethod
    async def exists(
        self,
        session: Any,
        conditions: dict[str, Any],
    ) -> bool:
        """Проверить существование записи по условиям."""
        ...

    @abstractmethod
    async def count(
        self,
        session: Any,
        filters: dict[str, Any] | None = None,
    ) -> int:
        """Подсчитать количество записей."""
        ...