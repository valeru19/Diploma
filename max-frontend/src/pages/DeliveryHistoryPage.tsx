/**
 * История завершённых отправок: сгруппировано по беседам, внутри группы — по времени (новые сверху).
 */
import { useCallback, useEffect, useMemo, useState } from "react";

import { DeliveryQueueItemDTO, listDeliveriesPage } from "@/api/deliveries";
import { EmptyState } from "@/components/EmptyState";
import { TableRowsSkeleton } from "@/components/Skeleton";
import { broadcastSourceLabel } from "@/lib/broadcastSource";
import { deliveryStatusBadgeClass, deliveryStatusLabel } from "@/lib/deliveryStatus";
import { PageErrorToast } from "@/components/PageErrorToast";
import { extractApiError } from "@/lib/errors";
import { formatHistoryMessageLabel } from "@/lib/messageDisplay";

const PAGE_SIZE = 50;

function chatDisplayTitle(item: DeliveryQueueItemDTO): string {
  const t = item.chat_title?.trim();
  return t && t.length > 0 ? t : "Беседа без названия";
}

function eventTime(item: DeliveryQueueItemDTO): number {
  const raw = item.delivered_at ?? item.scheduled_at;
  return new Date(raw).getTime();
}

function formatEventTime(item: DeliveryQueueItemDTO): string {
  const raw = item.delivered_at ?? item.scheduled_at;
  return new Date(raw).toLocaleString("ru-RU", { dateStyle: "short", timeStyle: "medium" });
}

export function DeliveryHistoryPage() {
  const [items, setItems] = useState<DeliveryQueueItemDTO[]>([]);
  const [total, setTotal] = useState(0);
  const [skip, setSkip] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const reload = useCallback(async () => {
    setLoading(true);
    try {
      const page = await listDeliveriesPage(skip, PAGE_SIZE, "history");
      setItems(page.items);
      setTotal(page.total);
    } catch (err: unknown) {
      setError(extractApiError(err) ?? "Не удалось загрузить историю");
    } finally {
      setLoading(false);
    }
  }, [skip]);

  useEffect(() => {
    void reload();
  }, [reload]);

  const grouped = useMemo(() => {
    const byChat = new Map<string, DeliveryQueueItemDTO[]>();
    for (const item of items) {
      const name = chatDisplayTitle(item);
      const list = byChat.get(name) ?? [];
      list.push(item);
      byChat.set(name, list);
    }
    return [...byChat.entries()]
      .map(([chatTitle, rows]) => {
        const sorted = [...rows].sort((a, b) => eventTime(b) - eventTime(a));
        return { chatTitle, rows: sorted, latest: eventTime(sorted[0]!) };
      })
      .sort((a, b) => b.latest - a.latest);
  }, [items]);

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const currentPage = Math.floor(skip / PAGE_SIZE) + 1;

  return (
    <>
      <PageErrorToast message={error} onDismiss={() => setError(null)} />

      <div className="card card--surface">
        <div className="card__head">
          <h2 className="card__title page-section-title page-section-title--inline">История отправки сообщений</h2>
          <span className="muted">
            Всего: {total} · стр. {currentPage}/{totalPages}
          </span>
        </div>
        <div className="row row--actions-sm">
          <button type="button" className="secondary" disabled={skip <= 0} onClick={() => setSkip((s) => Math.max(0, s - PAGE_SIZE))}>
            Назад
          </button>
          <button
            type="button"
            className="secondary"
            disabled={skip + PAGE_SIZE >= total}
            onClick={() => setSkip((s) => s + PAGE_SIZE)}
          >
            Вперёд
          </button>
          <button type="button" className="secondary" onClick={() => void reload()}>
            Обновить
          </button>
        </div>

        {loading ? (
          <TableRowsSkeleton rows={8} />
        ) : grouped.length === 0 ? (
          <EmptyState
            title="История пуста"
            hint="Здесь появятся успешные и неудачные попытки отправки из журнала broadcast_logs."
          />
        ) : (
          <div className="delivery-history">
            {grouped.map((group) => (
              <section key={group.chatTitle} className="delivery-history__group">
                <h3 className="delivery-history__group-title">{group.chatTitle}</h3>
                <div className="table-wrap table-wrap--history">
                  <table className="data-table data-table--history data-table--rows-hover">
                    <colgroup>
                      <col className="delivery-history__col-time" />
                      <col className="delivery-history__col-status" />
                      <col className="delivery-history__col-source" />
                      <col className="delivery-history__col-message" />
                    </colgroup>
                    <thead>
                      <tr>
                        <th>Время</th>
                        <th>Статус</th>
                        <th>Источник</th>
                        <th>Сообщение</th>
                      </tr>
                    </thead>
                    <tbody>
                      {group.rows.map((item) => {
                        const messageLabel = formatHistoryMessageLabel(item.text);
                        const timeLabel = formatEventTime(item);
                        const sourceLabel = broadcastSourceLabel(item.source);
                        return (
                          <tr key={item.primary_key}>
                            <td className="muted" data-label="Время" title={timeLabel}>
                              {timeLabel}
                            </td>
                            <td data-label="Статус">
                              <span
                                className={`badge ${deliveryStatusBadgeClass(item.status)}`}
                                title={deliveryStatusLabel(item.status)}
                              >
                                {deliveryStatusLabel(item.status)}
                              </span>
                            </td>
                            <td className="muted" data-label="Источник" title={sourceLabel}>
                              {sourceLabel}
                            </td>
                            <td
                              className="delivery-history__message"
                              data-label="Сообщение"
                              title={item.text.trim() || messageLabel}
                            >
                              {messageLabel}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </section>
            ))}
          </div>
        )}
      </div>
    </>
  );
}
