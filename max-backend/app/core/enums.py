"""Перечисления домена студенческого контура и ролей JWT."""

from enum import StrEnum


class UserRole(StrEnum):
    """Роль сессии Mini App в claim JWT `role`."""

    DEAN_OPERATOR = "dean_operator"
    STUDENT = "student"


class CertificateRequestStatus(StrEnum):
    """Жизненный цикл заявки на справку."""

    ACCEPTED = "accepted"
    IN_PROGRESS = "in_progress"
    READY = "ready"
    ISSUED = "issued"
    CANCELLED = "cancelled"

    @classmethod
    def active_statuses(cls) -> frozenset[str]:
        """Статусы, при которых повторный заказ того же вида блокируется."""
        return frozenset({cls.ACCEPTED, cls.IN_PROGRESS, cls.READY})


class StudyForm(StrEnum):
    """Форма обучения для фильтрации видов справок."""

    FULL_TIME = "full_time"
    PART_TIME = "part_time"
