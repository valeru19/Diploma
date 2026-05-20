"""Проверка восстановления User из кэша для merge(load=False)."""

from datetime import UTC, datetime

from sqlalchemy import inspect as sa_inspect
from sqlalchemy.orm import make_transient_to_detached
from sqlalchemy.orm.attributes import set_committed_value

from app.api.services.auth_service import AuthService
from app.models.user import User
from app.repositories.auth_user_cache_repository import CachedUserRecord


def test_rebuild_user_from_cache_is_detached() -> None:
    cached = CachedUserRecord(
        primary_key=1,
        max_user_id=42,
        username="u",
        display_name="User",
        password_verified=True,
        password_verified_at=datetime(2026, 1, 1, tzinfo=UTC),
        last_login_at=None,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
        updated_at=datetime(2026, 1, 2, tzinfo=UTC),
    )
    user = AuthService._rebuild_user_from_cache(cached)
    state = sa_inspect(user)
    assert state.detached
    assert user.primary_key == 1
    assert user.max_user_id == 42
    assert user.password_verified is True


def test_transient_user_without_detach_rejected_by_merge_contract() -> None:
    """Документирует причину make_transient_to_detached: plain User() — transient."""
    user = User(primary_key=1, max_user_id=2, password_verified=True)
    set_committed_value(user, "created_at", datetime.now(UTC))
    set_committed_value(user, "updated_at", datetime.now(UTC))
    assert sa_inspect(user).transient
    make_transient_to_detached(user)
    assert sa_inspect(user).detached
