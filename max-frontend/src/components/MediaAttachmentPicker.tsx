/**
 * Контролируемый выбор нескольких вложений для сообщения.
 *
 * Родитель держит items/onChange (паттерн controlled component).
 * Файлы валидируются через validateMediaFile до добавления в список.
 * Загрузка на сервер — не здесь, а в resolveMediaAssetIds при submit формы.
 */
import { useId, useRef, type ChangeEvent } from "react";

import type { MediaAssetDTO } from "@/api/media";
import {
  MEDIA_ACCEPT,
  MEDIA_HINT,
  MEDIA_MAX_FILES_PER_MESSAGE,
  formatBytes,
  mediaKindFromFilename,
  mediaKindLabel,
  validateMediaFile,
} from "@/lib/mediaLimits";

export type MediaPickerItem = {
  /** Стабильный ключ в списке (локальный или id с сервера). */
  key: string;
  /** Локальный файл до загрузки на сервер. */
  file?: File;
  /** Уже загруженный asset (редактирование / после upload). */
  uploaded?: MediaAssetDTO;
};

function itemLabel(item: MediaPickerItem): string {
  if (item.uploaded) {
    return item.uploaded.original_filename;
  }
  return item.file?.name ?? "Файл";
}

function itemSize(item: MediaPickerItem): number {
  if (item.uploaded) {
    return item.uploaded.file_size_bytes;
  }
  return item.file?.size ?? 0;
}

function itemKind(item: MediaPickerItem): string {
  if (item.uploaded) {
    return mediaKindLabel(item.uploaded.max_upload_type);
  }
  const name = item.file?.name ?? "";
  return mediaKindLabel(mediaKindFromFilename(name) ?? "file");
}

function kindIcon(kind: string): string {
  switch (kind) {
    case "Фото":
      return "🖼";
    case "Видео":
      return "🎬";
    case "Аудио":
      return "🎵";
    default:
      return "📄";
  }
}

type MediaAttachmentPickerProps = {
  items: MediaPickerItem[];
  onChange: (items: MediaPickerItem[]) => void;
  disabled?: boolean;
  compact?: boolean;
  onValidationError?: (message: string) => void;
};

export function MediaAttachmentPicker({
  items,
  onChange,
  disabled = false,
  compact = false,
  onValidationError,
}: MediaAttachmentPickerProps) {
  const inputId = useId();
  const inputRef = useRef<HTMLInputElement>(null);

  /** Добавление из <input type="file" multiple>: лимит 10, дедуп по имени+размеру. */
  const addFiles = (fileList: FileList | null) => {
    if (!fileList?.length) return;
    const remaining = MEDIA_MAX_FILES_PER_MESSAGE - items.length;
    if (remaining <= 0) {
      onValidationError?.(`Не более ${MEDIA_MAX_FILES_PER_MESSAGE} файлов на одно сообщение.`);
      if (inputRef.current) inputRef.current.value = "";
      return;
    }
    const next = [...items];
    const toAdd = Array.from(fileList).slice(0, remaining);
    if (toAdd.length < fileList.length) {
      onValidationError?.(`Добавлено только ${toAdd.length} файлов (лимит ${MEDIA_MAX_FILES_PER_MESSAGE}).`);
    }
    for (const file of toAdd) {
      const validationError = validateMediaFile(file);
      if (validationError) {
        onValidationError?.(validationError);
        continue;
      }
      const duplicate = next.some(
        (item) =>
          (item.file?.name === file.name && item.file?.size === file.size) ||
          item.uploaded?.original_filename === file.name,
      );
      if (duplicate) {
        onValidationError?.(`Файл «${file.name}» уже добавлен.`);
        continue;
      }
      next.push({
        key: `local-${file.name}-${file.size}-${file.lastModified}-${Math.random().toString(36).slice(2, 8)}`,
        file,
      });
    }
    onChange(next);
    if (inputRef.current) {
      inputRef.current.value = "";
    }
  };

  const onInputChange = (event: ChangeEvent<HTMLInputElement>) => {
    addFiles(event.target.files);
  };

  const removeItem = (key: string) => {
    onChange(items.filter((item) => item.key !== key));
  };

  return (
    <div className={`media-upload-block${compact ? " media-upload-block--compact" : ""}`}>
      <div className="media-upload-block__header">
        <span className="media-upload-block__label" id={`${inputId}-label`}>
          Вложения (фото, видео, аудио, файл)
        </span>
        <button
          type="button"
          className="secondary btn--sm"
          disabled={disabled}
          onClick={() => inputRef.current?.click()}
        >
          Добавить файлы
        </button>
      </div>
      <input
        ref={inputRef}
        id={inputId}
        type="file"
        accept={MEDIA_ACCEPT}
        multiple
        className="media-upload-block__input media-upload-block__input--hidden"
        aria-labelledby={`${inputId}-label`}
        disabled={disabled}
        onChange={onInputChange}
      />
      {items.length > 0 ? (
        <ul className="media-file-list" aria-live="polite">
          {items.map((item) => {
            const kind = itemKind(item);
            return (
              <li key={item.key} className="media-file-list__item">
                <span className="media-file-list__icon" aria-hidden>
                  {kindIcon(kind)}
                </span>
                <div className="media-file-list__body">
                  <span className="media-file-list__name" title={itemLabel(item)}>
                    {itemLabel(item)}
                  </span>
                  <span className="media-file-list__meta">
                    {kind} · {formatBytes(itemSize(item))}
                    {item.uploaded ? ` · #${item.uploaded.primary_key}` : ""}
                  </span>
                </div>
                <button
                  type="button"
                  className="media-file-list__remove secondary btn--xs btn-hover-danger"
                  disabled={disabled}
                  aria-label={`Удалить ${itemLabel(item)}`}
                  onClick={() => removeItem(item.key)}
                >
                  Удалить
                </button>
              </li>
            );
          })}
        </ul>
      ) : (
        <p className="muted media-upload-block__empty">Файлы не выбраны. Нажмите «Добавить файлы».</p>
      )}
      <p className="muted media-upload-block__hint">{MEDIA_HINT}</p>
    </div>
  );
}
