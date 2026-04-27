from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db_helper import db_helper


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """
    Генератор транзакционной сессии для операций записи.

    Реализует паттерн Unit of Work: все изменения внутри одного
    HTTP-запроса либо фиксируются целиком (commit), либо откатываются
    целиком (rollback). Это гарантирует консистентность данных.

    Используется как FastAPI Depends или как Dishka-зависимость
    для хендлеров, которые пишут в БД.

    Поток выполнения:
      1. Открывается сессия (BEGIN транзакции на уровне БД).
      2. Хендлер получает session и делает свою работу (flush/add).
      3. Если исключений нет — commit() фиксирует все изменения.
      4. Если выброшено исключение — rollback() отменяет всё.
      5. Сессия закрывается в любом случае (async with).
    """
    async with db_helper.session_factory() as session:
        try:
            yield session          # здесь выполняется код хендлера
            await session.commit() # фиксируем только если не было исключений
        except Exception:
            await session.rollback() # откатываем при любой ошибке
            raise                    # пробрасываем исключение дальше


async def get_readonly_session() -> AsyncGenerator[AsyncSession, None]:
    """
    Генератор сессии только для чтения (SELECT-запросы).

    Не делает commit — изменения невозможны по соглашению.
    Используется в хендлерах, которые только читают данные:
    списки, детали объектов, аналитика.

    Преимущества перед get_session():
      - Нет накладных расходов на commit/rollback.
      - Явно сигнализирует читателю кода: этот хендлер ничего не пишет.
      - В будущем можно направить на read-replica PostgreSQL.
    """
    async with db_helper.session_factory() as session:
        try:
            yield session
        finally:
            # close() явно освобождает соединение обратно в пул,
            # даже если выброшено исключение.
            await session.close()