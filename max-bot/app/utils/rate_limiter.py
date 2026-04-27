import asyncio
import time


class SimpleRateLimiter:
    """
    Инфраструктурная нода ограничения RPS.

    Сейчас бот отправляет сообщение на старте, но бесед может быть несколько.
    Лимитер делает паузу между запросами к MAX API и снижает риск упереться
    в лимиты платформы.
    """

    def __init__(self, requests_per_second: float) -> None:
        self._interval = 1 / max(requests_per_second, 1)
        self._last_request_at = 0.0

    async def wait(self) -> None:
        """Ждет, если предыдущий запрос был слишком недавно."""

        now = time.monotonic()
        elapsed = now - self._last_request_at
        to_sleep = self._interval - elapsed
        if to_sleep > 0:
            await asyncio.sleep(to_sleep)
        self._last_request_at = time.monotonic()
