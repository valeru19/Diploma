/**
 * Связка UI вложений (MediaAttachmentPicker) и API сообщений.
 *
 * Паттерн «отложенная загрузка»:
 * - В форме хранятся File + уже загруженные asset (при редактировании).
 * - На submit вызывается resolveMediaAssetIds — только тогда идёт POST /media/upload для новых File.
 * - Порядок id в массиве = порядок файлов в списке (sort_order на бэке).
 */
import { uploadMedia } from "@/api/media";
import type { MediaPickerItem } from "@/components/MediaAttachmentPicker";

/** Загружает новые File на сервер; для uploaded — только primary_key. */
export async function resolveMediaAssetIds(items: MediaPickerItem[]): Promise<number[]> {
  const ids: number[] = [];
  for (const item of items) {
    if (item.uploaded) {
      ids.push(item.uploaded.primary_key);
      continue;
    }
    if (item.file) {
      const uploaded = await uploadMedia(item.file);
      ids.push(uploaded.primary_key);
    }
  }
  return ids;
}

export function mediaItemsFromMessage(
  mediaAssets: MessageMediaAssetLike[],
): MediaPickerItem[] {
  return mediaAssets.map((asset) => ({
    key: `asset-${asset.primary_key}`,
    uploaded: asset,
  }));
}

export interface MessageMediaAssetLike {
  primary_key: number;
  original_filename: string;
  mime_type: string;
  max_upload_type: string;
  file_size_bytes: number;
}
