"""
Глобальные обработчики доменных исключений → HTTP-ответы.

Роутеры не перехватывают try/except: сервис бросает исключение, FastAPI вызывает handler.
"""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.api.services.auth_service import (
    InvalidDeanPasswordException,
    InvalidInitDataException,
    PasswordAttemptBlockedException,
    UserNotActiveException,
)
from app.api.services.media_service import MediaUploadValidationError
from app.api.services.message_service import (
    InvalidAuthorException,
    InvalidMediaAssetException,
    MessageDeleteForbiddenException,
)
from app.core.exceptions import (
    CertificateRequestDuplicateException,
    ContingentMismatchException,
    ForbiddenException,
    InvalidCertificateOrderException,
    MaxPlatformUnavailableException,
    NotFoundException,
    SessionProbeDisabledException,
    ValidationException,
)


def register_exception_handlers(app: FastAPI) -> None:
    """Регистрирует все exception handlers на приложении."""

    @app.exception_handler(NotFoundException)
    async def not_found_handler(_request: Request, exc: NotFoundException) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"detail": exc.detail},
        )

    @app.exception_handler(ValidationException)
    async def validation_handler(_request: Request, exc: ValidationException) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"detail": exc.detail},
        )

    @app.exception_handler(MaxPlatformUnavailableException)
    async def max_platform_unavailable_handler(
        _request: Request, exc: MaxPlatformUnavailableException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"detail": exc.detail},
        )

    @app.exception_handler(InvalidInitDataException)
    async def invalid_init_data_handler(
        _request: Request, _exc: InvalidInitDataException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"detail": "Неверные данные initData MAX"},
        )

    @app.exception_handler(InvalidDeanPasswordException)
    async def invalid_dean_password_handler(
        _request: Request, _exc: InvalidDeanPasswordException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"detail": "Неверный ключ доступа"},
        )

    @app.exception_handler(PasswordAttemptBlockedException)
    async def password_attempt_blocked_handler(
        _request: Request, exc: PasswordAttemptBlockedException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            content={"detail": "Слишком много попыток ввода пароля. Повторите позже"},
            headers={"Retry-After": str(exc.retry_after_seconds)},
        )

    @app.exception_handler(UserNotActiveException)
    async def user_not_active_handler(_request: Request, _exc: UserNotActiveException) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={"detail": "Требуется подтверждение пароля деканата"},
        )

    @app.exception_handler(ContingentMismatchException)
    async def contingent_mismatch_handler(
        _request: Request, _exc: ContingentMismatchException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"detail": "Не удалось подтвердить данные обучающегося"},
        )

    @app.exception_handler(CertificateRequestDuplicateException)
    async def certificate_duplicate_handler(
        _request: Request, _exc: CertificateRequestDuplicateException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"detail": "Активная заявка этого вида уже существует"},
        )

    @app.exception_handler(InvalidCertificateOrderException)
    async def invalid_certificate_order_handler(
        _request: Request, _exc: InvalidCertificateOrderException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"detail": "Некорректные параметры заказа справки"},
        )

    @app.exception_handler(ForbiddenException)
    async def forbidden_handler(_request: Request, exc: ForbiddenException) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={"detail": exc.detail},
        )

    @app.exception_handler(InvalidAuthorException)
    async def invalid_author_handler(_request: Request, _exc: InvalidAuthorException) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"detail": "Указанный автор сообщения не найден"},
        )

    @app.exception_handler(InvalidMediaAssetException)
    async def invalid_media_asset_handler(
        _request: Request, _exc: InvalidMediaAssetException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"detail": "Вложение с указанным идентификатором не найдено"},
        )

    @app.exception_handler(MessageDeleteForbiddenException)
    async def message_delete_forbidden_handler(
        _request: Request, _exc: MessageDeleteForbiddenException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={"detail": "Удалять сообщение может только его автор или администратор"},
        )

    @app.exception_handler(MediaUploadValidationError)
    async def media_upload_validation_handler(
        _request: Request, exc: MediaUploadValidationError
    ) -> JSONResponse:
        detail = str(exc)
        status_code = (
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE
            if "превышает" in detail.lower() or "exceeds" in detail.lower()
            else status.HTTP_400_BAD_REQUEST
        )
        return JSONResponse(status_code=status_code, content={"detail": detail})

    @app.exception_handler(SessionProbeDisabledException)
    async def session_probe_disabled_handler(
        _request: Request, _exc: SessionProbeDisabledException
    ) -> JSONResponse:
        return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content={"detail": "Not found"})

    @app.exception_handler(ValueError)
    async def value_error_handler(_request: Request, exc: ValueError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"detail": str(exc)},
        )
