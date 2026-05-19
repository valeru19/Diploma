"""Утилиты для типобезопасной работы с результатами SQLAlchemy execute(DML)."""

from typing import Any, cast

from sqlalchemy.engine import CursorResult
from sqlalchemy.engine.result import Result


def rows_affected(result: Result[Any]) -> int:
    """
    Возвращает rowcount после DELETE/UPDATE.

    AsyncSession.execute для DML возвращает CursorResult; basedpyright типизирует как Result[Any].
    """
    cursor = cast(CursorResult[Any], result)
    return int(cursor.rowcount or 0)
