/** Подписи источника записи в broadcast_logs (scope=history). */

const LABELS: Record<string, string> = {
  delivery_worker: "Очередь доставки",
  web: "Веб-интерфейс",
  api: "API",
  bot: "Бот",
  startup: "Стартовая рассылка",
  manual: "Вручную",
};

export function broadcastSourceLabel(source: string | null | undefined): string {
  if (!source?.trim()) {
    return "—";
  }
  return LABELS[source] ?? source;
}
