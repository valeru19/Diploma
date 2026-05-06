from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.base import Base

if TYPE_CHECKING:
    from app.models.chat import Chat
    from app.models.message import Message


class DeliveryQueue(Base):
    """
    Очередь доставки сообщения в конкретную беседу.

    Каждая запись соответствует одной паре "сообщение -> беседа" и хранит
    плановое время доставки, фактическое время отправки и статус обработки.
    """

    __table_args__ = (
        # Не допускаем дубли одной и той же Message в один и тот же Chat.
        UniqueConstraint("message_primary_key", "chat_primary_key", name="uq_delivery_queue_message_chat"),
    )

    # message_primary_key: какую Message отправлять.
    message_primary_key: Mapped[int] = mapped_column(
        ForeignKey("messages.primary_key"),
        nullable=False,
        index=True,
    )
    # chat_primary_key: в какой Chat отправлять.
    chat_primary_key: Mapped[int] = mapped_column(
        ForeignKey("chats.primary_key"),
        nullable=False,
        index=True,
    )
    # scheduled_at: плановая дата/время, после которой dispatch может брать запись в работу.
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    # delivered_at: фактическое время успешной отправки (если отправка состоялась).
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # status: состояние жизненного цикла pending -> queued -> processing -> sent/failed/cancelled.
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending", index=True)
    # attempts: количество попыток сетевой отправки.
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # last_error: текст последней ошибки для диагностики.
    last_error: Mapped[str | None] = mapped_column(String(1000), nullable=True)

    # message/chat: ORM-связи для выборки текста и max_chat_id без ручных join.
    message: Mapped["Message"] = relationship(back_populates="queue_items")
    chat: Mapped["Chat"] = relationship(back_populates="queue_items")
