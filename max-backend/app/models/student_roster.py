from typing import TYPE_CHECKING, ClassVar

from sqlalchemy import Boolean, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.base import Base

if TYPE_CHECKING:
    from app.models.certificate_request import CertificateRequest
    from app.models.user import User


class StudentRoster(Base):
    """Эталонная запись контингента обучающегося (white list / импорт ERP)."""

    __tablename__: ClassVar[str] = "student_roster"

    external_student_id: Mapped[str] = mapped_column(String(64), nullable=False)
    external_student_id_normalized: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True, index=True
    )
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name_normalized: Mapped[str] = mapped_column(String(255), nullable=False)
    study_group: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    gender: Mapped[str] = mapped_column(String(16), nullable=False)
    study_form: Mapped[str] = mapped_column(String(32), nullable=False)
    user_primary_key: Mapped[int | None] = mapped_column(
        ForeignKey("users.primary_key"),
        nullable=True,
        index=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="import")

    user: Mapped["User | None"] = relationship(back_populates="student_roster")
    certificate_requests: Mapped[list["CertificateRequest"]] = relationship(
        back_populates="student_roster"
    )
