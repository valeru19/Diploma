/**
 * Локальный каталог бесед (таблица chats) и список бесед из MAX API.
 *
 * DeliveriesPage использует listMaxPlatformChats для чекбоксов;
 * syncChatsFromMaxPlatform — кнопка «Обновить из MAX» на ChatsPage.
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

/** Беседы MAX, где добавлен бот (GET /chats на стороне платформы). */
export async function listMaxPlatformChats(): Promise<MaxPlatformChatDTO[]> {
  const { data } = await apiClient.get<MaxPlatformChatDTO[]>("/chats/from-max-platform");
  return data;
}

/** Создаёт в БД строки chats по списку MAX и возвращает обновлённый каталог. */
export async function syncChatsFromMaxPlatform(): Promise<ChatDTO[]> {
  const { data } = await apiClient.post<ChatDTO[]>("/chats/sync-from-max-platform");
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

export async function updateChat(
  primaryKey: number,
  payload: { title?: string | null; is_active?: boolean | null },
): Promise<ChatDTO> {
  const { data } = await apiClient.patch<ChatDTO>(`/chats/${primaryKey}`, payload);
  return data;
}

export async function deleteChat(primaryKey: number): Promise<void> {
  await apiClient.delete(`/chats/${primaryKey}`);
}
