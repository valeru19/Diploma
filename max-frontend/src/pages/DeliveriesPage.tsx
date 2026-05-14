/**
 * Экран «Очередь доставки»: постановка сообщения в очередь (сейчас / по расписанию),
 * выбор бесед из MAX API, пагинация таблицы очереди.
 *
 * HTTP вызывается через `@/api/deliveries`, `@/api/chats`, `@/api/messages`.
 * Ошибки API разбираются через `extractApiError` из `@/lib/errors`.
 */
import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";

import {
  DeliveryQueueItemDTO,
  cancelDelivery,
  listDeliveriesPage,
  scheduleDelivery,
  sendNow,
} from "@/api/deliveries";
import { listMaxPlatformChats, type MaxPlatformChatDTO } from "@/api/chats";
import { listMessages, type MessageDTO } from "@/api/messages";
import { extractApiError } from "@/lib/errors";
import { messagePreview } from "@/lib/text";
import { EmptyState } from "@/components/EmptyState";
import { FieldsetChatsSkeleton, TableRowsSkeleton } from "@/components/Skeleton";

/** Размер страницы очереди при запросе `listDeliveriesPage`. */
const PAGE_SIZE = 25;

/** Сборка локальной даты и времени из полей `<input type="date|time">` в `Date` (локальная зона браузера). */
function parseScheduleLocal(dateStr: string, timeStr: string): Date | null {
  if (!dateStr || !timeStr) return null;
  const d = new Date(`${dateStr}T${timeStr}`);
  return Number.isNaN(d.getTime()) ? null : d;
}

/** Человекочитаемый обратный отсчёт до плановой отправки (для блока планировщика). */
function formatCountdownRu(ms: number): string {
  if (ms <= 0) return "0 сек";
  const totalSec = Math.floor(ms / 1000);
  const days = Math.floor(totalSec / 86400);
  const hours = Math.floor((totalSec % 86400) / 3600);
  const mins = Math.floor((totalSec % 3600) / 60);
  const secs = totalSec % 60;
  const parts: string[] = [];
  if (days > 0) parts.push(`${days} д`);
  if (hours > 0 || days > 0) parts.push(`${hours} ч`);
  if (mins > 0 || hours > 0 || days > 0) parts.push(`${mins} мин`);
  if (days === 0 && hours === 0) parts.push(`${secs} сек`);
  else if (secs > 0 && mins === 0 && hours === 0) parts.push(`${secs} сек`);
  return parts.join(" ") || `${secs} сек`;
}

/** Подпись беседы в чекбокс-сетке: только название, без max_chat_id в UI. */
function platformChatCaption(row: MaxPlatformChatDTO): string {
  const t = row.title?.trim();
  return t && t.length > 0 ? t : "Беседа без названия";
}

function IconCalendar() {
  return (
    <svg className="schedule-picker__glyph" viewBox="0 0 24 24" width="20" height="20" aria-hidden>
      <rect x="3.5" y="5" width="17" height="15.5" rx="2" fill="none" stroke="currentColor" strokeWidth="1.75" />
      <path d="M3.5 10h17M8 5V2.5M16 5V2.5" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" />
    </svg>
  );
}

function IconClock() {
  return (
    <svg className="schedule-picker__glyph" viewBox="0 0 24 24" width="20" height="20" aria-hidden>
      <path
        fill="none"
        stroke="currentColor"
        strokeWidth="1.75"
        strokeLinecap="round"
        strokeLinejoin="round"
        d="M12 8v4l3 2m6-2a9 9 0 1 1-18 0 9 9 0 0 1 18 0Z"
      />
    </svg>
  );
}

export function DeliveriesPage() {
  const [items, setItems] = useState<DeliveryQueueItemDTO[]>([]);
  const [total, setTotal] = useState<number>(0);
  const [skip, setSkip] = useState<number>(0);
  const [messageId, setMessageId] = useState<string>("");
  const [selectedChatIds, setSelectedChatIds] = useState<Set<number>>(() => new Set());
  const [scheduleDate, setScheduleDate] = useState<string>("");
  const [scheduleTime, setScheduleTime] = useState<string>("");
  const [tick, setTick] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<boolean>(false);
  const [messages, setMessages] = useState<MessageDTO[]>([]);
  const [platformChats, setPlatformChats] = useState<MaxPlatformChatDTO[]>([]);
  const [loadingRefs, setLoadingRefs] = useState<boolean>(true);
  const [loadingQueue, setLoadingQueue] = useState<boolean>(true);

  const scheduleTarget = useMemo(() => parseScheduleLocal(scheduleDate, scheduleTime), [scheduleDate, scheduleTime]);

  useEffect(() => {
    if (!scheduleDate || !scheduleTime) return;
    const id = window.setInterval(() => setTick((n) => n + 1), 1000);
    return () => window.clearInterval(id);
  }, [scheduleDate, scheduleTime]);

  const countdownLabel = useMemo(() => {
    if (!scheduleTarget) return null;
    const now = Date.now();
    const diff = scheduleTarget.getTime() - now;
    if (diff <= 0) return "Время уже прошло";
    return `До отправки: ${formatCountdownRu(diff)}`;
  }, [scheduleTarget, tick]);

  const previewLabel = useMemo(() => {
    if (!scheduleTarget) return "Выберите дату и время";
    return scheduleTarget.toLocaleString("ru-RU", { dateStyle: "long", timeStyle: "short" });
  }, [scheduleTarget]);

  const reload = useCallback(async () => {
    setLoadingQueue(true);
    try {
      const page = await listDeliveriesPage(skip, PAGE_SIZE);
      setItems(page.items);
      setTotal(page.total);
    } catch (err: unknown) {
      setError(extractApiError(err) ?? "Не удалось получить очередь доставки");
    } finally {
      setLoadingQueue(false);
    }
  }, [skip]);

  const loadMessagesAndPlatform = useCallback(async () => {
    setLoadingRefs(true);
    try {
      const [msg, plat] = await Promise.all([listMessages(), listMaxPlatformChats()]);
      setMessages(msg);
      setPlatformChats(plat);
    } catch (err: unknown) {
      setError(extractApiError(err) ?? "Не удалось загрузить сообщения или беседы MAX");
    } finally {
      setLoadingRefs(false);
    }
  }, []);

  useEffect(() => {
    void reload();
  }, [reload]);

  useEffect(() => {
    void loadMessagesAndPlatform();
  }, [loadMessagesAndPlatform]);

  const toggleChat = (maxId: number) => {
    setSelectedChatIds((prev) => {
      const next = new Set(prev);
      if (next.has(maxId)) next.delete(maxId);
      else next.add(maxId);
      return next;
    });
  };

  const selectAllChats = () => {
    setSelectedChatIds(new Set(platformChats.map((c) => c.max_chat_id)));
  };

  const clearChats = () => {
    setSelectedChatIds(new Set());
  };

  const buildPayload = () => {
    const messagePrimaryKey = Number.parseInt(messageId, 10);
    const chat_ids = Array.from(selectedChatIds);
    return { messagePrimaryKey, chat_ids };
  };

  const onSendNow = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    const { messagePrimaryKey, chat_ids } = buildPayload();
    if (Number.isNaN(messagePrimaryKey) || chat_ids.length === 0) {
      setError("Выберите сообщение и хотя бы одну беседу (чекбоксы ниже).");
      return;
    }
    setBusy(true);
    try {
      await sendNow({ message_primary_key: messagePrimaryKey, chat_ids });
      await reload();
    } catch (err: unknown) {
      setError(extractApiError(err) ?? "Не удалось поставить в очередь");
    } finally {
      setBusy(false);
    }
  };

  const onSchedule = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    const { messagePrimaryKey, chat_ids } = buildPayload();
    const target = parseScheduleLocal(scheduleDate, scheduleTime);
    if (Number.isNaN(messagePrimaryKey) || chat_ids.length === 0 || !target) {
      setError("Выберите сообщение, беседы, дату и время отправки.");
      return;
    }
    if (target.getTime() <= Date.now()) {
      setError("Укажите время в будущем.");
      return;
    }
    const iso = target.toISOString();
    setBusy(true);
    try {
      await scheduleDelivery({
        message_primary_key: messagePrimaryKey,
        chat_ids,
        scheduled_at: iso,
      });
      await reload();
    } catch (err: unknown) {
      setError(extractApiError(err) ?? "Не удалось запланировать");
    } finally {
      setBusy(false);
    }
  };

  const onCancel = async (primaryKey: number) => {
    setError(null);
    try {
      await cancelDelivery(primaryKey);
      await reload();
    } catch (err: unknown) {
      setError(extractApiError(err) ?? "Не удалось отменить");
    }
  };

  const canCancel = (status: string) => status !== "sent" && status !== "cancelled";

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const currentPage = Math.floor(skip / PAGE_SIZE) + 1;

  return (
    <>
      {error && (
        <div className="card card--flash-error deliveries-error-banner">
          <div className="error">{error}</div>
          <div className="row row--actions-sm">
            <button type="button" className="secondary" onClick={() => setError(null)}>
              Закрыть
            </button>
          </div>
        </div>
      )}

      <div className="deliveries-layout">
        <div className="deliveries-layout__col deliveries-layout__col--compose">
          <div className="card card--surface deliveries-compose-card">
            <h2 className="page-section-title">Поставить в очередь доставки</h2>
            <div className="row row--actions-sm">
              <button type="button" className="secondary" disabled={busy || loadingRefs} onClick={() => void loadMessagesAndPlatform()}>
                {loadingRefs ? <span className="btn-sync__skeleton btn-sync__skeleton--narrow" aria-busy="true" /> : "Обновить списки"}
              </button>
            </div>
            <form onSubmit={onSendNow}>
              <select
                id="delivery-message-select"
                aria-label="Текст сообщения для доставки"
                value={messageId}
                disabled={busy || loadingRefs}
                onChange={(event) => setMessageId(event.target.value)}
              >
                <option value="">Выберите сообщение</option>
                {messages.map((m) => (
                  <option key={m.primary_key} value={String(m.primary_key)}>
                    #{m.primary_key}: {messagePreview(m.text, 72)}
                  </option>
                ))}
              </select>

              <fieldset className="fieldset-plain">
                <legend className="fieldset-legend">Беседы</legend>
                {loadingRefs ? (
                  <FieldsetChatsSkeleton />
                ) : platformChats.length === 0 ? (
                  <EmptyState title="Беседы MAX не найдены" hint="Синхронизируйте каталог на странице «Беседы», затем обновите списки." />
                ) : (
                  <>
                    <div className="row row--actions-sm">
                      <button type="button" className="secondary" disabled={busy} onClick={selectAllChats}>
                        Выбрать все
                      </button>
                      <button type="button" className="secondary" disabled={busy} onClick={clearChats}>
                        Снять выбор
                      </button>
                    </div>
                    <div className="chat-check-grid">
                      {platformChats.map((row) => (
                        <label key={row.max_chat_id} className="chat-check">
                          <input
                            type="checkbox"
                            checked={selectedChatIds.has(row.max_chat_id)}
                            disabled={busy}
                            onChange={() => toggleChat(row.max_chat_id)}
                          />
                          <span>{platformChatCaption(row)}</span>
                        </label>
                      ))}
                    </div>
                  </>
                )}
              </fieldset>

              <div className="row row--actions">
                <button type="submit" disabled={busy}>
                  Отправить сейчас
                </button>
              </div>
            </form>

            <form onSubmit={onSchedule} className="form--spaced deliveries-schedule-form">
              <div className="schedule-picker">
                <div className="schedule-picker__header">Плановая отправка</div>
                <div className="schedule-picker__row">
                  <div className="schedule-picker__field">
                    <label className="schedule-picker__field-label" htmlFor="delivery-schedule-date">
                      Дата
                    </label>
                    <div className="schedule-picker__control">
                      <IconCalendar />
                      <input
                        id="delivery-schedule-date"
                        type="date"
                        className="schedule-picker__input"
                        value={scheduleDate}
                        disabled={busy}
                        onChange={(e) => setScheduleDate(e.target.value)}
                      />
                    </div>
                  </div>
                  <div className="schedule-picker__field">
                    <label className="schedule-picker__field-label" htmlFor="delivery-schedule-time">
                      Время
                    </label>
                    <div className="schedule-picker__control">
                      <IconClock />
                      <input
                        id="delivery-schedule-time"
                        type="time"
                        step={60}
                        className="schedule-picker__input"
                        value={scheduleTime}
                        disabled={busy}
                        onChange={(e) => setScheduleTime(e.target.value)}
                      />
                    </div>
                  </div>
                </div>
                <div className="schedule-picker__preview">{previewLabel}</div>
                {scheduleTarget && countdownLabel && (
                  <div
                    className={`schedule-picker__countdown${scheduleTarget.getTime() <= Date.now() ? " schedule-picker__countdown--past" : ""}`}
                  >
                    {countdownLabel}
                  </div>
                )}
              </div>
              <div className="row row--actions">
                <button type="submit" disabled={busy}>
                  Запланировать
                </button>
              </div>
            </form>
          </div>
        </div>

        <div className="deliveries-layout__col deliveries-layout__col--queue">
          <div className="card card--surface deliveries-queue-card">
            <div className="card__head">
              <h2 className="card__title page-section-title page-section-title--inline">Очередь доставки</h2>
              <span className="muted">
                Всего: {total} · стр. {currentPage}/{totalPages}
              </span>
            </div>
            <div className="row row--actions-sm">
              <button
                type="button"
                className="secondary"
                disabled={busy || skip <= 0}
                onClick={() => setSkip((s) => Math.max(0, s - PAGE_SIZE))}
              >
                Назад
              </button>
              <button
                type="button"
                className="secondary"
                disabled={busy || skip + PAGE_SIZE >= total}
                onClick={() => setSkip((s) => s + PAGE_SIZE)}
              >
                Вперёд
              </button>
              <button type="button" className="secondary" disabled={busy} onClick={() => void reload()}>
                Обновить
              </button>
            </div>
            {loadingQueue ? (
              <TableRowsSkeleton rows={6} />
            ) : items.length === 0 ? (
              <EmptyState
                title="Очередь пуста"
                hint="На этой странице нет записей. Запланируйте доставку слева или перейдите на другую страницу пагинации."
              />
            ) : (
              <div className="deliveries-queue-table-wrap">
                <table className="data-table data-table--queue data-table--rows-hover">
                  <thead>
                    <tr>
                      <th>#</th>
                      <th>Статус</th>
                      <th>Сообщение</th>
                      <th>Чат</th>
                      <th>План</th>
                      <th />
                    </tr>
                  </thead>
                  <tbody>
                    {items.map((item) => {
                      const fullMsg = `#${item.message_primary_key}: ${item.text}`;
                      return (
                        <tr key={item.primary_key}>
                          <td className="muted data-table__id">{item.primary_key}</td>
                          <td>
                            <span className="badge">{item.status}</span>
                            <span className="muted data-table__attempts"> ×{item.attempts}</span>
                          </td>
                          <td className="deliveries-queue__message" title={fullMsg}>
                            <span className="deliveries-queue__message-inner">{fullMsg}</span>
                          </td>
                          <td className="deliveries-queue__chat" title={String(item.max_chat_id)}>
                            <span className="deliveries-queue__chat-inner">{item.max_chat_id}</span>
                          </td>
                          <td className="muted deliveries-queue__plan data-table__nowrap">
                            {new Date(item.scheduled_at).toLocaleString()}
                          </td>
                          <td className="data-table__actions">
                            {canCancel(item.status) && (
                              <button type="button" className="secondary" onClick={() => void onCancel(item.primary_key)}>
                                Отменить
                              </button>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
            {items.some((i) => i.last_error) && (
              <div className="form--spaced">
                {items
                  .filter((i) => i.last_error)
                  .map((i) => (
                    <div key={`err-${i.primary_key}`} className="error">
                      #{i.primary_key}: {i.last_error}
                    </div>
                  ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </>
  );
}
