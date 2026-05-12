from sqlalchemy import BigInteger, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.base import Base


class Chat(Base):
    """Беседа в MAX, куда бот может отправлять сообщения."""

    # max_chat_id: внешний идентификатор чата в MAX; именно его получает MAX API при отправке.
    max_chat_id: Mapped[int] = mapped_column(BigInteger, nullable=False, unique=True, index=True)
    # title: локальное читаемое имя чата (опционально), не участвует в маршрутизации доставки.
    title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # is_active: если False, worker пропускает отправку и помечает элемент очереди как failed.
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)

    # queue_items: ссылки на элементы очереди доставок в этот чат.
    queue_items: Mapped[list["DeliveryQueue"]] = relationship(back_populates="chat")
