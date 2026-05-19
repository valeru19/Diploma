/**
 * Загрузка файла на бэкенд (storage/uploads).
 *
 * Валидация на клиенте — lib/mediaLimits; окончательная — media_validation.py на API.
 */
import { apiClient } from "@/api/client";

export interface MediaAssetDTO {
  primary_key: number;
  original_filename: string;
  mime_type: string;
  file_size_bytes: number;
  max_upload_type: string;
}

/** Загрузка файла в storage/uploads; возвращает id для Message.media_asset_id. */
export async function uploadMedia(file: File): Promise<MediaAssetDTO> {
  const form = new FormData();
  form.append("file", file);
  const { data } = await apiClient.post<MediaAssetDTO>("/media/upload", form, {
    headers: { "Content-Type": "multipart/form-data" },
    timeout: 120_000,
  });
  return data;
}
