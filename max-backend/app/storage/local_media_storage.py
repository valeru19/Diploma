"""
Локальное хранилище медиа: storage/uploads/YYYY/MM/DD/{uuid}{ext}
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from app.storage.media_validation import ValidatedMediaMeta


class LocalMediaStorageError(Exception):
    """Ошибка записи или разрешения пути к файлу."""


@dataclass(frozen=True, slots=True)
class StoredMediaFile:
    """Результат сохранения на диск (относительный путь от корня uploads)."""

    relative_path: str
    absolute_path: Path


class LocalMediaStorage:
    def __init__(self, upload_root: Path) -> None:
        self._root = upload_root.resolve()
        self._root.mkdir(parents=True, exist_ok=True)

    @property
    def root(self) -> Path:
        return self._root

    def build_relative_path(self, meta: ValidatedMediaMeta) -> str:
        now = datetime.now(UTC)
        file_id = uuid.uuid4()
        return f"{now.year:04d}/{now.month:02d}/{now.day:02d}/{file_id}{meta.extension}"

    def resolve_relative_path(self, relative_path: str) -> Path:
        candidate = (self._root / relative_path).resolve()
        if not str(candidate).startswith(str(self._root)):
            raise LocalMediaStorageError("Invalid media path")
        return candidate

    def save_bytes(self, *, relative_path: str, data: bytes) -> StoredMediaFile:
        absolute = self.resolve_relative_path(relative_path)
        absolute.parent.mkdir(parents=True, exist_ok=True)
        absolute.write_bytes(data)
        return StoredMediaFile(relative_path=relative_path, absolute_path=absolute)

    def save_stream(
        self,
        stream,
        *,
        relative_path: str,
        max_bytes: int,
        chunk_size: int,
    ) -> tuple[StoredMediaFile, bytes, int]:
        """
        Пишет поток на диск чанками; возвращает (файл, первые ≤64 байт, размер).

        Raises:
            LocalMediaStorageError: превышен max_bytes.
        """
        absolute = self.resolve_relative_path(relative_path)
        absolute.parent.mkdir(parents=True, exist_ok=True)

        header = b""
        total = 0
        try:
            with absolute.open("wb") as output:
                while True:
                    chunk = stream.read(chunk_size)
                    if not chunk:
                        break
                    if not header:
                        header = chunk[:64]
                    total += len(chunk)
                    if total > max_bytes:
                        raise LocalMediaStorageError(
                            f"Размер файла превышает допустимый лимит ({max_bytes} байт)",
                        )
                    output.write(chunk)
        except Exception:
            if absolute.exists():
                absolute.unlink(missing_ok=True)
            raise

        return StoredMediaFile(relative_path=relative_path, absolute_path=absolute), header, total
