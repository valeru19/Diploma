import { apiClient } from "@/api/client";

export interface ChatDTO {
  primary_key: number;
  max_chat_id: number;
  title: string | null;
  is_active: boolean;
}

export async function listChats(): Promise<ChatDTO[]> {
  const { data } = await apiClient.get<ChatDTO[]>("/chats");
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
