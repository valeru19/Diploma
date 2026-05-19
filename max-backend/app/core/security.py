"""
Проверка подлинности MAX Web App initData и пароля деканата.

initData: алгоритм MAX — HMAC-SHA256 по отсортированным парам (кроме hash),
секрет = HMAC("WebAppData", bot_token). См. документацию MAX для Web Apps.
"""

import hashlib
import hmac
import json
import time
from urllib.parse import unquote_plus

from app.core.config import Settings


class MaxInitDataValidationError(Exception):
    """Ошибка проверки подписи или формата WebApp initData."""


def _parse_init_data_pairs(init_data: str) -> list[tuple[str, str]]:
    """Разбор query-string initData в пары key/value (URL-decoded)."""
    pairs: list[tuple[str, str]] = []
    for raw_pair in init_data.split("&"):
        if "=" not in raw_pair:
            raise MaxInitDataValidationError("invalid init_data pair format")
        key, value = raw_pair.split("=", 1)
        pairs.append((key, unquote_plus(value)))
    return pairs


def validate_max_init_data(init_data: str, settings: Settings) -> dict:
    """Валидирует подпись initData и возвращает декодированный payload."""

    pairs = _parse_init_data_pairs(init_data)
    hash_values = [value for key, value in pairs if key == "hash"]
    if len(hash_values) != 1:
        raise MaxInitDataValidationError("hash must be present exactly once")
    original_hash = hash_values[0]

    signing_pairs = [(key, value) for key, value in pairs if key != "hash"]
    signing_pairs.sort(key=lambda item: item[0])
    launch_params = "\n".join(f"{key}={value}" for key, value in signing_pairs)

    secret_key = hmac.new(
        b"WebAppData",
        settings.max_token.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    calculated_hash = hmac.new(
        secret_key,
        launch_params.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(calculated_hash, original_hash):
        raise MaxInitDataValidationError("hash validation failed")

    payload = {key: value for key, value in signing_pairs}
    auth_date_raw = payload.get("auth_date")
    if auth_date_raw is None:
        raise MaxInitDataValidationError("auth_date is missing")
    try:
        auth_date = int(auth_date_raw)
    except ValueError as exc:
        raise MaxInitDataValidationError("invalid auth_date") from exc

    now_ts = int(time.time())
    if now_ts - auth_date > settings.auth_max_init_data_ttl_seconds:
        raise MaxInitDataValidationError("init_data expired")

    user_raw = payload.get("user")
    if user_raw is None:
        raise MaxInitDataValidationError("user payload is missing")
    try:
        user_data = json.loads(user_raw)
    except json.JSONDecodeError as exc:
        raise MaxInitDataValidationError("invalid user payload json") from exc

    return {
        "auth_date": auth_date,
        "query_id": payload.get("query_id"),
        "user": user_data,
    }


def verify_dean_password(password: str, settings: Settings) -> bool:
    """Сравнение SHA-256 пароля с DEAN_ACCESS_PASSWORD_SHA256 (constant-time)."""
    password_hash = hashlib.sha256(password.encode("utf-8")).hexdigest()
    return hmac.compare_digest(password_hash, settings.dean_access_password_sha256.lower())
