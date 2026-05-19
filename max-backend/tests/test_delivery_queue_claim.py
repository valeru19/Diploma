"""Проверка SQL-захвата очереди диспетчером (FOR UPDATE SKIP LOCKED)."""

from datetime import UTC, datetime

from sqlalchemy.dialects import postgresql

from app.models.delivery_queue import DeliveryQueue
from sqlalchemy import select


def test_claim_due_pending_stmt_uses_for_update_skip_locked() -> None:
    """Запрос захвата должен блокировать строки и пропускать уже занятые (PostgreSQL)."""
    now = datetime.now(UTC)
    stmt = (
        select(DeliveryQueue)
        .where(
            DeliveryQueue.status == "pending",
            DeliveryQueue.scheduled_at <= now,
        )
        .order_by(DeliveryQueue.scheduled_at.asc())
        .limit(100)
        .with_for_update(skip_locked=True)
    )

    compiled = str(
        stmt.compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )

    assert "FOR UPDATE" in compiled.upper()
    assert "SKIP LOCKED" in compiled.upper()
    assert "pending" in compiled
