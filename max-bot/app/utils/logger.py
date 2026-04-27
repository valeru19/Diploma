import logging

import structlog


def setup_logging(level: str = "INFO") -> None:
    """
    Инициализирует структурированное логирование.

    JSON-формат удобнее обычного текста в Docker: по полям `event`, `level`,
    `timestamp`, `sent`, `failed` проще фильтровать стартовую отправку и ошибки.
    """
    logging.basicConfig(level=getattr(logging, level.upper(), logging.INFO))
    structlog.configure(
        processors=[
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.add_log_level,
            structlog.processors.JSONRenderer(),
        ]
    )


def get_logger(name: str):
    """Возвращает structlog logger для конкретного модуля."""

    return structlog.get_logger(name)
