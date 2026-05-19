"""
Сервис авторизации: MAX initData, пароль деканата, выпуск и отзыв JWT.

Связанные модули: security (HMAC initData), JwtTokenService, PasswordAttemptGuard, TokenRevocationStore.
"""

from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dto.auth import AuthSessionDTO, MaxInitAuthResponseDTO
from app.core.config import Settings
from app.core.jwt_token_service import IssuedAccessToken, JwtTokenError, JwtTokenService
from app.core.security import (
    MaxInitDataValidationError,
    validate_max_init_data,
    verify_dean_password,
)
from app.core.password_attempt_guard import PasswordAttemptBlockedError, PasswordAttemptGuard
from app.core.token_revocation_store import TokenRevocationStore
from app.models.user import User
from app.repositories.user_repository import UserRepository


class InvalidInitDataException(Exception):
    """initData не прошла валидацию MAX."""


class InvalidDeanPasswordException(Exception):
    """Введен неверный пароль деканата."""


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
    ) -> None:
        self._session = session
        self._user_repository = user_repository
        self._settings = settings
        self._jwt = jwt_token_service
        self._revocation = token_revocation_store
        self._password_guard = password_attempt_guard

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
        return self._issue_token(updated_user)

    def session_from_payload(self, payload: dict) -> AuthSessionDTO:
        max_user_id = int(payload["max_user_id"])
        return AuthSessionDTO(
            authenticated=True,
            user_primary_key=int(payload["sub"]),
            max_user_id=max_user_id,
            is_admin=self._settings.is_admin_max_user_id(max_user_id),
        )

    async def revoke_access_token(self, access_token: str) -> None:
        """
        Отзывает текущий access-токен: jti попадает в Redis denylist до exp.

        Вызывается при logout; невалидный токен игнорируется (идемпотентный logout).
        """
        try:
            payload = self._jwt.decode_access_token(access_token)
        except JwtTokenError:
            return

        jti = payload.get("jti")
        exp = payload.get("exp")
        if not isinstance(jti, str) or not isinstance(exp, int):
            return

        await self._revocation.revoke(jti, exp)

    async def _upsert_user_from_init_data(self, init_data: str) -> User:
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
        return self._jwt.issue_access_token(
            user_primary_key=user.primary_key,
            max_user_id=user.max_user_id,
        )
