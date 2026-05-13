import { apiClient } from "@/api/client";

export interface MessageDTO {
  primary_key: number;
  text: string;
  author_primary_key: number | null;
}

export async function listMessages(): Promise<MessageDTO[]> {
  const { data } = await apiClient.get<MessageDTO[]>("/messages");
  return data;
}

export async function getMessage(primaryKey: number): Promise<MessageDTO> {
  const { data } = await apiClient.get<MessageDTO>(`/messages/${primaryKey}`);
  return data;
}

export async function createMessage(payload: {
  text: string;
  author_primary_key?: number | null;
}): Promise<MessageDTO> {
  const { data } = await apiClient.post<MessageDTO>("/messages", payload);
  return data;
}

export async function updateMessage(primaryKey: number, text: string): Promise<MessageDTO> {
  const { data } = await apiClient.patch<MessageDTO>(`/messages/${primaryKey}`, { text });
  return data;
}

export async function deleteMessage(primaryKey: number): Promise<void> {
  await apiClient.delete(`/messages/${primaryKey}`);
}
