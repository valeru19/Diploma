"""
Сервис авторизации: MAX initData, пароль деканата, выпуск и отзыв JWT.

Связанные модули: security (HMAC initData), JwtTokenService, PasswordAttemptGuard, TokenRevocationStore.
"""

import logging
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dto.auth import AuthSessionDTO, MaxInitAuthResponseDTO
from app.core.config import Settings
from app.core.enums import UserRole
from app.core.request_context import set_current_user_id
from app.core.jwt_token_service import IssuedAccessToken, JwtTokenError, JwtTokenService
from app.core.exceptions import NotFoundException
from app.core.security import (
    MaxInitDataValidationError,
    validate_max_init_data,
    verify_dean_password,
)
from app.core.password_attempt_guard import PasswordAttemptBlockedError, PasswordAttemptGuard
from app.core.token_revocation_store import TokenRevocationStore
from app.models.user import User
from app.repositories.auth_user_cache_repository import (
    AuthUserCacheRepository,
    CachedUserRecord,
    user_to_cache_fields,
)
from app.repositories.student_roster_repository import StudentRosterRepository
from app.repositories.user_repository import UserRepository

logger = logging.getLogger(__name__)


class InvalidInitDataException(Exception):
    """initData не прошла валидацию MAX."""


class InvalidDeanPasswordException(Exception):
    """Введен неверный пароль деканата."""


class UserNotActiveException(Exception):
    """Пользователь не завершил вход (пароль деканата) или деактивирован логикой сервиса."""


class PasswordAttemptBlockedException(Exception):
    """Слишком много неудачных попыток: активен lockout или backoff в Redis."""

    def __init__(self, *, retry_after_seconds: int, reason: str) -> None:
        self.retry_after_seconds = retry_after_seconds
        self.reason = reason
        super().__init__(reason)


class AuthService:
    """Оркестрация логина и сессии; не хранит пароль — только SHA-256 из Settings."""

    def __init__(
        self,
        session: AsyncSession,
        user_repository: UserRepository,
        settings: Settings,
        jwt_token_service: JwtTokenService,
        token_revocation_store: TokenRevocationStore,
        password_attempt_guard: PasswordAttemptGuard,
        auth_user_cache_repository: AuthUserCacheRepository,
        student_roster_repository: StudentRosterRepository,
    ) -> None:
        self._session = session
        self._user_repository = user_repository
        self._settings = settings
        self._jwt = jwt_token_service
        self._revocation = token_revocation_store
        self._password_guard = password_attempt_guard
        self._user_cache = auth_user_cache_repository
        self._student_roster_repository = student_roster_repository

    async def get_current_user(self, token: str) -> User:
        """
        Текущий пользователь по access JWT.

        Fast path: Redis → merge(User, load=False). Fallback: PostgreSQL → запись в кэш.
        """
        try:
            payload = self._jwt.decode_access_token(token)
        except JwtTokenError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Недействительный или просроченный токен",
                headers={"WWW-Authenticate": "Bearer"},
            ) from exc

        jti = payload.get("jti")
        exp = payload.get("exp")
        if not isinstance(jti, str) or not isinstance(exp, int):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Недействительный или просроченный токен",
                headers={"WWW-Authenticate": "Bearer"},
            )

        if await self._revocation.is_revoked(jti):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Сессия завершена (выход из системы)",
                headers={"WWW-Authenticate": "Bearer"},
            )

        user_primary_key = int(payload["sub"])
        role = payload.get("role", UserRole.DEAN_OPERATOR)
        user = await self._load_user_fast_path(user_primary_key)
        if role != UserRole.STUDENT:
            self._ensure_user_is_active(user)
        set_current_user_id(user.primary_key)
        return user

    async def _load_user_fast_path(self, user_primary_key: int) -> User:
        """
        Загрузка User: Redis → merge(load=False), иначе SELECT по primary_key и запись в кэш.

        При недоступном Redis логируем предупреждение и идём в PostgreSQL.
        """
        cached_user = None
        try:
            cached_user = await self._user_cache.get_by_user_pk(user_primary_key)
        except Exception as exc:
            logger.warning(
                "Redis unavailable in get_current_user: %s. Falling back to DB.",
                exc,
            )

        if cached_user is not None:
            user = self._rebuild_user_from_cache(cached_user)
            if not user.password_verified:
                # Снимок после logout или до обновления кэша при входе по паролю.
                try:
                    await self._user_cache.delete_by_user_pk(user_primary_key)
                except Exception as exc:
                    logger.warning("Failed to drop stale user cache for pk %s: %s", user_primary_key, exc)
            else:
                merged = await self._session.merge(user, load=False)
                if merged is None:
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Пользователь не найден",
                        headers={"WWW-Authenticate": "Bearer"},
                    )
                return merged

        try:
            user = await self._user_repository.get_by_id(
                self._session,
                user_primary_key,
                raise_if_not_found=True,
            )
        except NotFoundException as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Пользователь не найден",
                headers={"WWW-Authenticate": "Bearer"},
            ) from exc
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Пользователь не найден",
                headers={"WWW-Authenticate": "Bearer"},
            )
        try:
            await self._user_cache.set_from_user_fields(fields=user_to_cache_fields(user))
        except Exception as exc:
            logger.warning("Failed to cache user %s: %s", user_primary_key, exc)
        return user

    @staticmethod
    def _rebuild_user_from_cache(cached: object) -> User:
        """
        Собирает detached User из Redis-снимка для merge(load=False) без SELECT.

        transient User() + set_committed_value по полям + make_transient_to_detached —
        иначе SQLAlchemy отклоняет merge(load=False) для неперсистентных объектов.
        """
        from sqlalchemy.orm import make_transient_to_detached
        from sqlalchemy.orm.attributes import set_committed_value

        assert isinstance(cached, CachedUserRecord)
        now = datetime.now(UTC)
        user = User()
        set_committed_value(user, "primary_key", cached.primary_key)
        set_committed_value(user, "max_user_id", cached.max_user_id)
        set_committed_value(user, "username", cached.username)
        set_committed_value(user, "display_name", cached.display_name)
        set_committed_value(user, "password_verified", cached.password_verified)
        set_committed_value(user, "password_verified_at", cached.password_verified_at)
        set_committed_value(user, "last_login_at", cached.last_login_at)
        set_committed_value(user, "created_at", cached.created_at or now)
        set_committed_value(user, "updated_at", cached.updated_at or now)
        make_transient_to_detached(user)
        return user

    async def _refresh_user_cache(self, user: User) -> None:
        """Сбрасывает устаревший Redis-снимок и записывает актуальные поля User."""
        try:
            await self._user_cache.delete_by_user_pk(user.primary_key)
            await self._user_cache.set_from_user_fields(fields=user_to_cache_fields(user))
        except Exception as exc:
            logger.warning("Failed to refresh user cache for pk %s: %s", user.primary_key, exc)

    @staticmethod
    def _ensure_user_is_active(user: User) -> None:
        """Блокирует доступ, если пользователь не прошёл пароль деканата (аналог is_active)."""
        if not user.password_verified:
            raise UserNotActiveException()

    async def authenticate_init_data(self, init_data: str) -> tuple[MaxInitAuthResponseDTO, IssuedAccessToken | None]:
        """Вход по initData; JWT только если password_verified уже true в БД."""
        user = await self._upsert_user_from_init_data(init_data)
        if not user.password_verified:
            return MaxInitAuthResponseDTO(password_required=True, authenticated=False), None

        updated_user = await self._user_repository.update(
            self._session,
            user.primary_key,
            last_login_at=datetime.now(UTC),
        )
        if updated_user is None:
            raise RuntimeError("User not found after last_login update")
        await self._refresh_user_cache(updated_user)
        return (
            MaxInitAuthResponseDTO(password_required=False, authenticated=True),
            self._issue_token(updated_user),
        )

    async def authenticate_with_password(self, init_data: str, password: str) -> IssuedAccessToken:
        """Проверка пароля деканата + guard; при успехе — password_verified и новый JWT."""
        user = await self._upsert_user_from_init_data(init_data)
        identity = PasswordAttemptGuard.identity_from_max_user_id(user.max_user_id)

        try:
            await self._password_guard.assert_can_attempt(identity)
        except PasswordAttemptBlockedError as exc:
            raise PasswordAttemptBlockedException(
                retry_after_seconds=exc.retry_after_seconds,
                reason=exc.reason,
            ) from exc

        if not verify_dean_password(password, self._settings):
            await self._password_guard.record_failure(identity)
            raise InvalidDeanPasswordException()

        await self._password_guard.record_success(identity)

        now = datetime.now(UTC)
        updated_user = await self._user_repository.update(
            self._session,
            user.primary_key,
            password_verified=True,
            password_verified_at=user.password_verified_at or now,
            last_login_at=now,
        )
        if updated_user is None:
            raise RuntimeError("User not found after password verification update")
        await self._refresh_user_cache(updated_user)
        return self._issue_token(updated_user)

    async def build_session_dto(self, user: User, token: str) -> AuthSessionDTO:
        """Собирает DTO сессии, подгружая профиль студента при необходимости."""
        payload = self._jwt.decode_access_token(token)
        role = payload.get("role", UserRole.DEAN_OPERATOR)
        student_roster_pk = payload.get("student_roster_pk")
        full_name: str | None = None
        study_group: str | None = None
        roster_pk_value = int(student_roster_pk) if isinstance(student_roster_pk, int) else None
        if role == UserRole.STUDENT and roster_pk_value is not None:
            roster = await self._student_roster_repository.get_by_id(
                self._session,
                roster_pk_value,
                raise_if_not_found=False,
            )
            if roster is not None:
                full_name = roster.full_name
                study_group = roster.study_group
        return AuthSessionDTO(
            authenticated=True,
            user_primary_key=user.primary_key,
            max_user_id=user.max_user_id,
            is_admin=self._settings.is_admin_max_user_id(user.max_user_id),
            role=str(role),
            student_roster_pk=roster_pk_value,
            full_name=full_name,
            study_group=study_group,
        )

    def session_from_user(self, user: User) -> AuthSessionDTO:
        """DTO сессии для GET /auth/max/me (без повторного обращения к БД)."""
        return AuthSessionDTO(
            authenticated=True,
            user_primary_key=user.primary_key,
            max_user_id=user.max_user_id,
            is_admin=self._settings.is_admin_max_user_id(user.max_user_id),
            role=UserRole.DEAN_OPERATOR,
        )

    async def revoke_access_token(self, access_token: str) -> None:
        """
        Выход: отзыв JWT, сброс password_verified, очистка кэша пользователя.

        После logout повторный вход по initData требует пароль деканата (password_required).
        Невалидный токен игнорируется (идемпотентный logout).
        """
        try:
            payload = self._jwt.decode_access_token(access_token)
        except JwtTokenError:
            return

        jti = payload.get("jti")
        exp = payload.get("exp")
        sub = payload.get("sub")
        if not isinstance(jti, str) or not isinstance(exp, int):
            return

        await self._revocation.revoke(jti, exp)

        role = payload.get("role", UserRole.DEAN_OPERATOR)
        if role == UserRole.STUDENT:
            return

        if not isinstance(sub, str) or not sub.isdigit():
            return

        user_primary_key = int(sub)
        updated = await self._user_repository.update(
            self._session,
            user_primary_key,
            password_verified=False,
        )
        if updated is None:
            logger.warning("Logout: user %s not found for password_verified reset", user_primary_key)
        try:
            await self._user_cache.delete_by_user_pk(user_primary_key)
        except Exception as exc:
            logger.warning("Logout: failed to clear user cache %s: %s", user_primary_key, exc)

    async def _upsert_user_from_init_data(self, init_data: str) -> User:
        """
        Валидация initData MAX (HMAC), поиск/создание User, синхронизация username и display_name.

        Вызывается из init и password перед выпуском JWT.
        """
        try:
            parsed = validate_max_init_data(init_data, self._settings)
        except MaxInitDataValidationError as exc:
            raise InvalidInitDataException() from exc

        user_data = parsed["user"]
        max_user_id = int(user_data["id"])
        username = user_data.get("username")
        display_name = " ".join(
            part for part in [user_data.get("first_name"), user_data.get("last_name")] if part
        ) or None

        user = await self._user_repository.find_by_field(
            self._session,
            "max_user_id",
            max_user_id,
            raise_if_not_found=False,
        )
        if user is None:
            return await self._user_repository.create(
                self._session,
                max_user_id=max_user_id,
                username=username,
                display_name=display_name,
                password_verified=False,
            )

        updated_user = await self._user_repository.update(
            self._session,
            user.primary_key,
            username=username,
            display_name=display_name,
        )
        if updated_user is None:
            raise RuntimeError("User not found during profile sync")
        return updated_user

    def _issue_token(self, user: User) -> IssuedAccessToken:
        """Выпуск access JWT с claims sub (user pk) и max_user_id."""
        return self._jwt.issue_access_token(
            user_primary_key=user.primary_key,
            max_user_id=user.max_user_id,
            role=UserRole.DEAN_OPERATOR,
        )
