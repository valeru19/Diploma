/**
 * Очередь доставки: постановка, отмена, список.
 *
 * chat_ids в теле — внешние max_chat_id из MAX (не primary_key таблицы chats).
 * scope=queue | history — активная очередь vs журнал broadcast_logs.
 */
import { apiClient } from "@/api/client";

export interface DeliveryQueueItemDTO {
  primary_key: number;
  message_primary_key: number;
  chat_primary_key: number;
  max_chat_id: number;
  chat_title: string | null;
  text: string;
  scheduled_at: string;
  delivered_at: string | null;
  status: string;
  attempts: number;
  last_error: string | null;
  /** Заполняется для scope=history (источник попытки в broadcast_logs). */
  source?: string | null;
}

export interface DeliveryQueuePageDTO {
  items: DeliveryQueueItemDTO[];
  total: number;
}

export type DeliveryListScope = "queue" | "history";

export async function listDeliveriesPage(
  skip: number,
  limit: number,
  scope: DeliveryListScope = "queue",
): Promise<DeliveryQueuePageDTO> {
  const { data } = await apiClient.get<DeliveryQueuePageDTO>("/deliveries", {
    params: { skip, limit, scope },
  });
  return data;
}

export interface DeliveryCreateResultDTO {
  message_primary_key: number;
  queue_item_primary_keys: number[];
  scheduled_at: string;
  created_count: number;
  updated_count?: number;
}

export interface DeliveryCreatePayload {
  message_primary_key: number;
  chat_ids: number[];
  source?: string;
  scheduled_at?: string | null;
}

export async function sendNow(payload: DeliveryCreatePayload): Promise<DeliveryCreateResultDTO> {
  const { data } = await apiClient.post<DeliveryCreateResultDTO>("/deliveries/send-now", {
    message_primary_key: payload.message_primary_key,
    chat_ids: payload.chat_ids,
    source: payload.source ?? "web",
  });
  return data;
}

export async function scheduleDelivery(payload: DeliveryCreatePayload): Promise<DeliveryCreateResultDTO> {
  const { data } = await apiClient.post<DeliveryCreateResultDTO>("/deliveries/schedule", {
    message_primary_key: payload.message_primary_key,
    chat_ids: payload.chat_ids,
    source: payload.source ?? "web",
    scheduled_at: payload.scheduled_at ?? null,
  });
  return data;
}

export async function cancelDelivery(primaryKey: number): Promise<DeliveryQueueItemDTO> {
  const { data } = await apiClient.post<DeliveryQueueItemDTO>(`/deliveries/${primaryKey}/cancel`);
  return data;
}

export async function getDeliveryItem(primaryKey: number): Promise<DeliveryQueueItemDTO> {
  const { data } = await apiClient.get<DeliveryQueueItemDTO>(`/deliveries/${primaryKey}`);
  return data;
}
