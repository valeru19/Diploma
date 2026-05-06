from sqlalchemy import BigInteger, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.base import Base

#TODO: зачем здесь text? не нужен ли  Message primary key?
class BroadcastLog(Base):
    """
    Журнал попыток отправки в MAX.

    `BroadcastLog` фиксирует только метаданные результата доставки:
    кто инициировал операцию, какую Message пытались отправить,
    в какой внешний чат, и итог (успех/ошибка).
    """

    # initiated_by: внутренний идентификатор инициатора (User primary key или 0 для системных запусков).
    initiated_by: Mapped[int] = mapped_column(BigInteger, nullable=False)
    # message_primary_key: ссылка на Message, контент берется из messages, а не дублируется в логе.
    message_primary_key: Mapped[int | None] = mapped_column(
        ForeignKey("messages.primary_key"),
        nullable=True,
        index=True,
    )
    # chat_id: внешний MAX chat id, куда выполнялась отправка.
    chat_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    # sent/failed: бинарные признаки результата попытки (обычно 1/0 или 0/1).
    sent: Mapped[int] = mapped_column(Integer, nullable=False)
    failed: Mapped[int] = mapped_column(Integer, nullable=False)
    # source: источник сценария, например startup/api/delivery_worker.
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="bot")
