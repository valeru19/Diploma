/**
 * CRUD каталога сообщений рассылки.
 *
 * Вложения передаются как media_asset_ids (после POST /media/upload).
 * DTO совпадает с бэкендом MessageDTO / MessageCreateRequestDTO.
 */
import { apiClient } from "@/api/client";

export interface MessageMediaItemDTO {
  primary_key: number;
  original_filename: string;
  mime_type: string;
  max_upload_type: string;
  file_size_bytes: number;
}

export interface MessageDTO {
  primary_key: number;
  text: string;
  author_primary_key: number | null;
  media_asset_id: number | null;
  media_asset_ids: number[];
  media_assets: MessageMediaItemDTO[];
}

export interface MessageCreatePayload {
  text?: string;
  author_primary_key?: number | null;
  media_asset_ids?: number[];
}

export interface MessageUpdatePayload {
  text?: string;
  media_asset_ids?: number[];
}

export async function listMessages(): Promise<MessageDTO[]> {
  const { data } = await apiClient.get<MessageDTO[]>("/messages");
  return data;
}

export async function getMessage(primaryKey: number): Promise<MessageDTO> {
  const { data } = await apiClient.get<MessageDTO>(`/messages/${primaryKey}`);
  return data;
}

export async function createMessage(payload: MessageCreatePayload): Promise<MessageDTO> {
  const { data } = await apiClient.post<MessageDTO>("/messages", {
    text: payload.text ?? "",
    author_primary_key: payload.author_primary_key ?? null,
    media_asset_ids: payload.media_asset_ids ?? [],
  });
  return data;
}

// Запись через POST: внешний reverse-proxy режет PATCH/DELETE (405), поэтому
// используем POST-алиасы бэкенда вместо apiClient.patch/delete.
export async function updateMessage(primaryKey: number, payload: MessageUpdatePayload): Promise<MessageDTO> {
  const { data } = await apiClient.post<MessageDTO>(`/messages/${primaryKey}/update`, payload);
  return data;
}

export async function deleteMessage(primaryKey: number): Promise<void> {
  await apiClient.post(`/messages/${primaryKey}/delete`);
}
