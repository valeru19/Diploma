from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.base import Base
from app.core.enums import CertificateRequestStatus

if TYPE_CHECKING:
    from app.models.certificate_request_event import CertificateRequestEvent
    from app.models.certificate_type import CertificateType
    from app.models.student_roster import StudentRoster
    from app.models.user import User


class CertificateRequest(Base):
    """Заявка обучающегося на оформление справки."""

    student_roster_id: Mapped[int] = mapped_column(
        ForeignKey("student_roster.primary_key"),
        nullable=False,
        index=True,
    )
    certificate_type_id: Mapped[int] = mapped_column(
        ForeignKey("certificate_types.primary_key"),
        nullable=False,
        index=True,
    )
    variant_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    language: Mapped[str] = mapped_column(String(16), nullable=False, default="ru")
    copies_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=CertificateRequestStatus.ACCEPTED,
        index=True,
    )
    assigned_operator_user_pk: Mapped[int | None] = mapped_column(
        ForeignKey("users.primary_key"),
        nullable=True,
    )
    dean_notified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    student_last_notified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    student_roster: Mapped["StudentRoster"] = relationship(back_populates="certificate_requests")
    certificate_type: Mapped["CertificateType"] = relationship(back_populates="certificate_requests")
    assigned_operator: Mapped["User | None"] = relationship(
        foreign_keys=[assigned_operator_user_pk]
    )
    events: Mapped[list["CertificateRequestEvent"]] = relationship(
        back_populates="certificate_request",
        order_by="CertificateRequestEvent.primary_key",
    )
