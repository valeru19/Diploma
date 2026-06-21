from typing import TYPE_CHECKING, ClassVar

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.base import Base

if TYPE_CHECKING:
    from app.models.certificate_request import CertificateRequest
    from app.models.user import User


class CertificateRequestEvent(Base):
    """Аудит смены статуса заявки на справку."""

    __tablename__: ClassVar[str] = "certificate_events"

    certificate_request_id: Mapped[int] = mapped_column(
        ForeignKey("certificate_requests.primary_key"),
        nullable=False,
        index=True,
    )
    from_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    to_status: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_user_pk: Mapped[int | None] = mapped_column(
        ForeignKey("users.primary_key"),
        nullable=True,
    )

    certificate_request: Mapped["CertificateRequest"] = relationship(back_populates="events")
    actor: Mapped["User | None"] = relationship(foreign_keys=[actor_user_pk])
