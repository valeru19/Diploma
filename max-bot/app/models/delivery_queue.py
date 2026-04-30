from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.base import Base


class DeliveryQueue(Base):
    """
    Очередь доставки сообщения в конкретную беседу.

    Каждая запись соответствует одной паре "сообщение -> беседа" и хранит
    плановое время доставки, фактическое время отправки и статус обработки.
    """

    __table_args__ = (
        UniqueConstraint("message_primary_key", "chat_primary_key", name="uq_delivery_queue_message_chat"),
    )

    message_primary_key: Mapped[int] = mapped_column(
        ForeignKey("messages.primary_key"),
        nullable=False,
        index=True,
    )
    chat_primary_key: Mapped[int] = mapped_column(
        ForeignKey("chats.primary_key"),
        nullable=False,
        index=True,
    )
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending", index=True)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error: Mapped[str | None] = mapped_column(String(1000), nullable=True)

    message: Mapped["Message"] = relationship(back_populates="queue_items")
    chat: Mapped["Chat"] = relationship(back_populates="queue_items")
