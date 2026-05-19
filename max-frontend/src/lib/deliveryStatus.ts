/** Статусы элемента очереди доставки (бэкенд / worker). */

export type DeliveryStatusKey =
  | "pending"
  | "queued"
  | "processing"
  | "retrying"
  | "sent"
  | "cancelled"
  | "failed";

const LABELS: Record<string, string> = {
  pending: "Ожидает",
  queued: "В очереди",
  processing: "Отправляется",
  retrying: "Повтор",
  sent: "Отправлено",
  cancelled: "Отменено",
  failed: "Ошибка",
};

/** Подпись статуса на русском. */
export function deliveryStatusLabel(status: string): string {
  return LABELS[status] ?? status;
}

/** CSS-модификатор бейджа: success (зелёный), danger (красный), warning (жёлтый). */
export function deliveryStatusBadgeClass(status: string): string {
  switch (status) {
    case "sent":
      return "badge--success";
    case "cancelled":
    case "failed":
      return "badge--danger";
    case "pending":
    case "queued":
    case "processing":
    case "retrying":
      return "badge--warning";
    default:
      return "";
  }
}

export const QUEUE_ACTIVE_STATUSES = new Set(["pending", "queued", "processing", "retrying"]);

export function chatDisplayTitle(chatTitle: string | null | undefined): string {
  const t = chatTitle?.trim();
  return t && t.length > 0 ? t : "Беседа без названия";
}
