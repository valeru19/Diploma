class NotFoundException(Exception):
    """Сущность не найдена в хранилище."""

    def __init__(self, detail: str | None = None) -> None:
        self.detail = detail
        super().__init__(detail or "Not found")


class ValidationException(Exception):
    """Ошибка бизнес-валидации входных данных (контракт use-case, не HTTP)."""

    def __init__(self, detail: str) -> None:
        self.detail = detail
        super().__init__(detail)


class SessionProbeDisabledException(Exception):
    """Диагностика cookie отключена (AUTH_SESSION_PROBE_ENABLED=false)."""
