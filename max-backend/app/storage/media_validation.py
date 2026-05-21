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
    (b"RIFF", "audio/wav"),  # уточняется ниже: WEBP или WAVE
    (b"%PDF", "application/pdf"),
    (b"PK\x03\x04", "application/zip"),  # docx, xlsx, pptx, odt (OOXML / OpenDocument)
]

_ALLOWED_EXTENSIONS: dict[str, set[str]] = {
    "image": {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".tiff", ".tif", ".heic"},
    "video": {".mp4", ".mov", ".mkv", ".webm"},
    "audio": {".mp3", ".wav", ".m4a", ".aac", ".ogg"},
    "file": {
        ".pdf",
        ".xps",
        ".doc",
        ".docx",
        ".xls",
        ".xlsx",
        ".ppt",
        ".pptx",
        ".odt",
        ".ods",
        ".odp",
        ".rtf",
        ".txt",
        ".zip",
    },
}

# Расширения документов Office/OpenDocument — содержимое ZIP (OOXML), как у docx.
_OOXML_ZIP_EXTENSIONS = frozenset({".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp"})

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
        raise MediaValidationError("У файла должно быть расширение")
    return lower[lower.rfind(".") :]


def sniff_mime_type(header: bytes) -> str | None:
    if len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        return "image/webp"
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
        raise MediaValidationError(f"Расширение «{ext}» не поддерживается")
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
            raise MediaValidationError(f"Размер файла превышает допустимый лимит ({max_bytes} байт)")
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
        raise MediaValidationError(
            f"Размер файла превышает лимит для типа «{max_upload_type}» ({limit} байт)"
        )

    detected_mime = sniff_mime_type(header)
    if detected_mime is None:
        if max_upload_type == "file" and extension in _ALLOWED_EXTENSIONS["file"]:
            detected_mime = "application/octet-stream"
        else:
            raise MediaValidationError("Не удалось определить тип файла по содержимому")

    if max_upload_type == "image" and not detected_mime.startswith("image/"):
        raise MediaValidationError("Содержимое файла не соответствует расширению изображения")
    if max_upload_type == "video" and not detected_mime.startswith("video/"):
        raise MediaValidationError("Содержимое файла не соответствует расширению видео")
    if max_upload_type == "audio" and not detected_mime.startswith("audio/"):
        raise MediaValidationError("Содержимое файла не соответствует расширению аудио")
    if extension == ".pdf" and not header.startswith(b"%PDF"):
        raise MediaValidationError("Содержимое файла не соответствует формату PDF")
    if extension in _OOXML_ZIP_EXTENSIONS and detected_mime != "application/zip":
        raise MediaValidationError("Содержимое файла не соответствует формату документа Office")

    return ValidatedMediaMeta(
        mime_type=detected_mime,
        max_upload_type=max_upload_type,
        extension=extension,
    )
