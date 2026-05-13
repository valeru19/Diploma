import base64
import hashlib
import hmac
import json
import time
from datetime import UTC, datetime, timedelta
from urllib.parse import unquote_plus

from app.core.config import Settings


class MaxInitDataValidationError(Exception):
    """Ошибка проверки подписи или формата WebApp initData."""


def _parse_init_data_pairs(init_data: str) -> list[tuple[str, str]]:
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
    password_hash = hashlib.sha256(password.encode("utf-8")).hexdigest()
    return hmac.compare_digest(password_hash, settings.dean_access_password_sha256.lower())


def issue_access_token(user_primary_key: int, max_user_id: int, settings: Settings) -> str:
    now = datetime.now(UTC)
    expires_at = now + timedelta(minutes=settings.jwt_access_token_ttl_minutes)
    payload = {
        "sub": str(user_primary_key),
        "max_user_id": max_user_id,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    header = {"alg": "HS256", "typ": "JWT"}
    header_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header_b64}.{payload_b64}".encode("utf-8")
    signature = hmac.new(settings.jwt_secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    signature_b64 = _b64url_encode(signature)
    return f"{header_b64}.{payload_b64}.{signature_b64}"


def decode_access_token(token: str, settings: Settings) -> dict:
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("invalid token format")

    header_b64, payload_b64, signature_b64 = parts
    signing_input = f"{header_b64}.{payload_b64}".encode("utf-8")
    expected_signature = hmac.new(
        settings.jwt_secret.encode("utf-8"),
        signing_input,
        hashlib.sha256,
    ).digest()
    actual_signature = _b64url_decode(signature_b64)
    if not hmac.compare_digest(expected_signature, actual_signature):
        raise ValueError("invalid token signature")

    payload_raw = _b64url_decode(payload_b64)
    payload = json.loads(payload_raw.decode("utf-8"))
    exp = int(payload.get("exp", 0))
    if exp <= int(time.time()):
        raise ValueError("token expired")
    return payload


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("utf-8").rstrip("=")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)
