/**
 * Лимиты и белый список расширений для вложений.
 *
 * Должны совпадать с app/storage/media_validation.py и Settings MEDIA_*_MAX_BYTES.
 * Расхождение (например .webp только на фронте) приведёт к 400 на upload.
 *
 * max_upload_type на бэке: image | video | audio | file → тип в MAX API POST /uploads?type=…
 */

export const MEDIA_IMAGE_MAX_BYTES = 10 * 1024 * 1024;
export const MEDIA_VIDEO_MAX_BYTES = 50 * 1024 * 1024;
export const MEDIA_AUDIO_MAX_BYTES = 20 * 1024 * 1024;
export const MEDIA_FILE_MAX_BYTES = 20 * 1024 * 1024;

const IMAGE_EXT = new Set([".jpg", ".jpeg", ".png", ".gif", ".webp"]);
const VIDEO_EXT = new Set([".mp4", ".mov", ".webm", ".mkv"]);
const AUDIO_EXT = new Set([".mp3", ".wav", ".m4a", ".aac", ".ogg"]);
const FILE_EXT = new Set([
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
]);

export type MediaUploadKind = "image" | "video" | "audio" | "file";

export function mediaKindFromFilename(name: string): MediaUploadKind | null {
  const ext = name.includes(".") ? name.slice(name.lastIndexOf(".")).toLowerCase() : "";
  if (IMAGE_EXT.has(ext)) return "image";
  if (VIDEO_EXT.has(ext)) return "video";
  if (AUDIO_EXT.has(ext)) return "audio";
  if (FILE_EXT.has(ext)) return "file";
  return null;
}

function maxBytesForKind(kind: MediaUploadKind): number {
  switch (kind) {
    case "image":
      return MEDIA_IMAGE_MAX_BYTES;
    case "video":
      return MEDIA_VIDEO_MAX_BYTES;
    case "audio":
      return MEDIA_AUDIO_MAX_BYTES;
    case "file":
      return MEDIA_FILE_MAX_BYTES;
  }
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} КБ`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} МБ`;
}

/** Проверка до отправки на POST /media/upload. */
export function validateMediaFile(file: File): string | null {
  const kind = mediaKindFromFilename(file.name);
  if (!kind) {
    return "Формат не поддерживается. Допустимы фото, видео, аудио и документы (см. подсказку ниже).";
  }
  const limit = maxBytesForKind(kind);
  if (file.size > limit) {
    return `Файл слишком большой для типа «${kind}» (максимум ${formatBytes(limit)}).`;
  }
  if (file.size === 0) {
    return "Пустой файл загрузить нельзя.";
  }
  return null;
}

export const MEDIA_ACCEPT =
  ".jpg,.jpeg,.png,.gif,.webp,.mp4,.mov,.webm,.mkv,.mp3,.wav,.m4a,.aac,.ogg,.pdf,.xps,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.odt,.ods,.odp,.rtf,.txt,.zip";

export const MEDIA_HINT =
  "До 10 файлов. Фото (в т.ч. WebP), видео, аудио. Документы: PDF, Word, Excel, PowerPoint, OpenDocument, TXT, ZIP. Несколько фото — одним сообщением в MAX; документы и смешанные типы — отдельными. Лимиты: фото 10 МБ, видео 50 МБ, аудио и файлы 20 МБ.";

export const MEDIA_MAX_FILES_PER_MESSAGE = 10;

export function mediaKindLabel(kind: string): string {
  switch (kind) {
    case "image":
      return "Фото";
    case "video":
      return "Видео";
    case "audio":
      return "Аудио";
    case "file":
      return "Файл";
    default:
      return kind;
  }
}
