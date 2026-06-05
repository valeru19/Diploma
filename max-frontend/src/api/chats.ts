/**
 * Локальный каталог бесед (таблица chats) и список бесед из MAX API.
 *
 * Каталог наполняется автоматически: бэкенд периодически подтягивает беседы,
 * в которые добавлен бот. DeliveriesPage использует listMaxPlatformChats для чекбоксов.
 */
import { apiClient } from "@/api/client";

export interface ChatDTO {
  primary_key: number;
  max_chat_id: number;
  title: string | null;
  is_active: boolean;
}

/** Беседа из MAX (бот в участниках), плюс флаг записи в локальной таблице chats. */
export interface MaxPlatformChatDTO {
  max_chat_id: number;
  title: string | null;
  in_catalog: boolean;
  catalog_primary_key: number | null;
  /** false — беседа выключена в каталоге и скрыта на странице очереди. */
  catalog_is_active: boolean | null;
}

export async function listChats(): Promise<ChatDTO[]> {
  const { data } = await apiClient.get<ChatDTO[]>("/chats");
  return data;
}

/** Синхронизация с MAX (новые беседы с ботом) + актуальный каталог. Для страницы «Беседы». */
export async function syncChatsCatalog(): Promise<ChatDTO[]> {
  const { data } = await apiClient.post<ChatDTO[]>("/chats/sync-catalog");
  return data;
}

/** Беседы MAX, где добавлен бот (GET /chats на стороне платформы). */
export async function listMaxPlatformChats(): Promise<MaxPlatformChatDTO[]> {
  const { data } = await apiClient.get<MaxPlatformChatDTO[]>("/chats/from-max-platform");
  return data;
}

export async function getChat(primaryKey: number): Promise<ChatDTO> {
  const { data } = await apiClient.get<ChatDTO>(`/chats/${primaryKey}`);
  return data;
}

export async function createChat(payload: {
  max_chat_id: number;
  title?: string;
  is_active?: boolean;
}): Promise<ChatDTO> {
  const { data } = await apiClient.post<ChatDTO>("/chats", payload);
  return data;
}

// Запись через POST: внешний reverse-proxy режет PATCH/DELETE (405), поэтому
// используем POST-алиасы бэкенда вместо apiClient.patch/delete.
export async function updateChat(
  primaryKey: number,
  payload: { title?: string | null; is_active?: boolean | null },
): Promise<ChatDTO> {
  const { data } = await apiClient.post<ChatDTO>(`/chats/${primaryKey}/update`, payload);
  return data;
}

export async function deleteChat(primaryKey: number): Promise<void> {
  await apiClient.post(`/chats/${primaryKey}/delete`);
}
