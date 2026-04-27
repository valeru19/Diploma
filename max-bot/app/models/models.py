from sqlalchemy import BigInteger, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.base import Base


class BroadcastLog(Base):
    """
    DB-нода журнала отправок.

    Таблица хранит не очередь и не состояние сценария, а только факт попытки:
    кто инициировал отправку, в какую беседу, какой текст был отправлен и чем
    закончился вызов MAX API. Для MAX id используем BIGINT, потому что chat_id
    может выходить за диапазон int32.
    """
    initiated_by: Mapped[int] = mapped_column(BigInteger, nullable=False)
    chat_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    text: Mapped[str] = mapped_column(String(4000), nullable=False)
    sent: Mapped[int] = mapped_column(Integer, nullable=False)
    failed: Mapped[int] = mapped_column(Integer, nullable=False)
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="bot")
