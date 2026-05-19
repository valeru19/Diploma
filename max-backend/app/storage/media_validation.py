"""
Валидация загружаемых медиа: расширение, magic bytes, лимит размера.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import BinaryIO

# Сигнатуры (magic bytes) → MIME
_MAGIC_PREFIXES: list[tuple[bytes, str]] = [
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"GIF87a", "image/gif"),
    (b"GIF89a", "image/gif"),
    (b"BM", "image/bmp"),
    (b"II*\x00", "image/tiff"),
    (b"MM\x00*", "image/tiff"),
    (b"\x00\x00\x00\x18ftypmp4", "video/mp4"),
    (b"\x00\x00\x00\x1cftypmp4", "video/mp4"),
    (b"\x00\x00\x00\x20ftypmp4", "video/mp4"),
    (b"\x1a\x45\xdf\xa3", "video/webm"),
    (b"ID3", "audio/mpeg"),
    (b"\xff\xfb", "audio/mpeg"),
    (b"\xff\xf3", "audio/mpeg"),
    (b"\xff\xf2", "audio/mpeg"),
    (b"RIFF", "audio/wav"),  # уточняется ниже при необходимости
]

_ALLOWED_EXTENSIONS: dict[str, set[str]] = {
    "image": {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tiff", ".tif", ".heic"},
    "video": {".mp4", ".mov", ".mkv", ".webm"},
    "audio": {".mp3", ".wav", ".m4a", ".aac", ".ogg"},
    "file": {".pdf", ".doc", ".docx", ".txt", ".zip"},
}

_EXTENSION_TO_MAX_TYPE: dict[str, str] = {}
for max_type, extensions in _ALLOWED_EXTENSIONS.items():
    for ext in extensions:
        _EXTENSION_TO_MAX_TYPE[ext.lower()] = max_type


class MediaValidationError(Exception):
    """Файл не прошёл проверку MIME/размера/расширения."""


@dataclass(frozen=True, slots=True)
class ValidatedMediaMeta:
    mime_type: str
    max_upload_type: str
    extension: str


def extension_from_filename(filename: str) -> str:
    lower = filename.lower().strip()
    if "." not in lower:
        raise MediaValidationError("File must have an extension")
    return lower[lower.rfind(".") :]


def sniff_mime_type(header: bytes) -> str | None:
    for prefix, mime in _MAGIC_PREFIXES:
        if header.startswith(prefix):
            if mime == "audio/wav" and len(header) >= 12 and header[8:12] != b"WAVE":
                continue
            return mime
    if len(header) >= 12 and header[4:8] == b"ftyp":
        return "video/mp4"
    return None


def validate_extension(extension: str) -> str:
    ext = extension.lower()
    if ext not in _EXTENSION_TO_MAX_TYPE:
        raise MediaValidationError(f"Extension {ext} is not allowed")
    return _EXTENSION_TO_MAX_TYPE[ext]


def max_bytes_for_upload_type(max_upload_type: str, *, image_max: int, video_max: int, audio_max: int, file_max: int) -> int:
    limits = {
        "image": image_max,
        "video": video_max,
        "audio": audio_max,
        "file": file_max,
    }
    return limits.get(max_upload_type, file_max)


def read_stream_with_limit(
    stream: BinaryIO,
    *,
    max_bytes: int,
    chunk_size: int,
) -> tuple[bytes, int]:
    """
    Читает поток чанками; при превышении max_bytes — MediaValidationError.

    Returns:
        (первые 64 байта для magic, полный размер)
    """
    header = b""
    total = 0
    while True:
        chunk = stream.read(chunk_size)
        if not chunk:
            break
        if total == 0:
            header = chunk[:64]
        total += len(chunk)
        if total > max_bytes:
            raise MediaValidationError(f"File exceeds maximum size ({max_bytes} bytes)")
    return header, total


def validate_uploaded_file(
    *,
    original_filename: str,
    header: bytes,
    total_bytes: int,
    image_max_bytes: int,
    video_max_bytes: int,
    audio_max_bytes: int,
    file_max_bytes: int,
) -> ValidatedMediaMeta:
    extension = extension_from_filename(original_filename)
    max_upload_type = validate_extension(extension)

    limit = max_bytes_for_upload_type(
        max_upload_type,
        image_max=image_max_bytes,
        video_max=video_max_bytes,
        audio_max=audio_max_bytes,
        file_max=file_max_bytes,
    )
    if total_bytes > limit:
        raise MediaValidationError(f"File exceeds limit for {max_upload_type} ({limit} bytes)")

    detected_mime = sniff_mime_type(header)
    if detected_mime is None:
        if max_upload_type == "file" and extension in _ALLOWED_EXTENSIONS["file"]:
            detected_mime = "application/octet-stream"
        else:
            raise MediaValidationError("Could not detect file type from content (magic bytes)")

    if max_upload_type == "image" and not detected_mime.startswith("image/"):
        raise MediaValidationError("File content does not match image extension")
    if max_upload_type == "video" and not detected_mime.startswith("video/"):
        raise MediaValidationError("File content does not match video extension")
    if max_upload_type == "audio" and not detected_mime.startswith("audio/"):
        raise MediaValidationError("File content does not match audio extension")

    return ValidatedMediaMeta(
        mime_type=detected_mime,
        max_upload_type=max_upload_type,
        extension=extension,
    )
