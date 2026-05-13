class NotFoundException(Exception):
    """Исключение для случаев, когда сущность не найдена в хранилище."""


class ValidationException(Exception):
    """Ошибка бизнес-валидации входных данных (контракт use-case, не HTTP)."""

    def __init__(self, detail: str) -> None:
        self.detail = detail
        super().__init__(detail)
