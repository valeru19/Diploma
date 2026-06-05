/**
 * Экран «Очередь доставки»: постановка сообщения в очередь (сейчас / по расписанию),
 * выбор бесед из MAX API, пагинация таблицы очереди.
 *
 * HTTP вызывается через `@/api/deliveries`, `@/api/chats`, `@/api/messages`.
 * Ошибки API разбираются через `extractApiError` из `@/lib/errors`.
 */
import { useCallback, useEffect, useMemo, useRef, useState, type FormEvent } from "react";

import { isMaxWebAppClient } from "@/auth/maxWebApp";

import {
  DeliveryQueueItemDTO,
  cancelDelivery,
  listDeliveriesPage,
  scheduleDelivery,
  sendNow,
} from "@/api/deliveries";
import { listMaxPlatformChats, type MaxPlatformChatDTO } from "@/api/chats";
import { listMessages, type MessageDTO } from "@/api/messages";
import { formatMessageLabel } from "@/lib/messageDisplay";
import { deliveryStatusBadgeClass, deliveryStatusLabel } from "@/lib/deliveryStatus";
import { PageErrorToast } from "@/components/PageErrorToast";
import { extractApiError } from "@/lib/errors";
import {
  MAX_CHAT_IDS_PER_REQUEST,
  normalizeChatIds,
  parsePositiveInt,
  SCHEDULE_MIN_FUTURE_MS,
  validateDeliverySelection,
  validateScheduleDate,
} from "@/lib/validation";
import { onPickerFocusKeepViewport } from "@/lib/focusScroll";
import { openNativePicker } from "@/lib/openNativePicker";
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

function chatDisplayTitle(item: DeliveryQueueItemDTO): string {
  const t = item.chat_title?.trim();
  return t && t.length > 0 ? t : "Беседа без названия";
}

/** Обратный отсчёт до scheduled_at для строки очереди. */
function untilSendLabel(item: DeliveryQueueItemDTO, nowMs: number): { text: string; tone: "active" | "due" | "past" } {
  if (item.status === "processing") {
    return { text: "Отправляется…", tone: "active" };
  }
  const diff = new Date(item.scheduled_at).getTime() - nowMs;
  if (diff <= 0) {
    if (item.status === "queued" || item.status === "retrying") {
      return { text: "Скоро", tone: "due" };
    }
    return { text: "Сейчас", tone: "due" };
  }
  return { text: formatCountdownRu(diff), tone: "active" };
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

const SCHEDULE_HOURS = Array.from({ length: 24 }, (_, i) => String(i).padStart(2, "0"));
const SCHEDULE_MINUTES = Array.from({ length: 60 }, (_, i) => String(i).padStart(2, "0"));

/** В MAX WebView `<input type="time">` часто не открывается — часы и минуты через select. */
function ScheduleTimeSelect({
  value,
  onChange,
  disabled,
}: {
  value: string;
  onChange: (hhmm: string) => void;
  disabled: boolean;
}) {
  const match = /^(\d{2}):(\d{2})$/.exec(value);
  const hour = match?.[1] ?? "12";
  const minute = match?.[2] ?? "00";

  return (
    <div className="schedule-picker__time-select">
      <select
        className="schedule-picker__time-part"
        aria-label="Час отправки"
        value={hour}
        disabled={disabled}
        onChange={(e) => onChange(`${e.target.value}:${minute}`)}
      >
        {SCHEDULE_HOURS.map((h) => (
          <option key={h} value={h}>
            {h}
          </option>
        ))}
      </select>
      <span className="schedule-picker__time-sep" aria-hidden>
        :
      </span>
      <select
        className="schedule-picker__time-part"
        aria-label="Минуты отправки"
        value={minute}
        disabled={disabled}
        onChange={(e) => onChange(`${hour}:${e.target.value}`)}
      >
        {SCHEDULE_MINUTES.map((m) => (
          <option key={m} value={m}>
            {m}
          </option>
        ))}
      </select>
    </div>
  );
}

export function DeliveriesPage() {
  // items/total/skip — пагинация GET /deliveries?scope=queue; poll каждые 3 с
  const [items, setItems] = useState<DeliveryQueueItemDTO[]>([]);
  const [total, setTotal] = useState<number>(0);
  const [skip, setSkip] = useState<number>(0);
  const [messageId, setMessageId] = useState<string>("");
  const [selectedChatIds, setSelectedChatIds] = useState<Set<number>>(() => new Set());
  const [scheduleDate, setScheduleDate] = useState<string>("");
  const [scheduleTime, setScheduleTime] = useState<string>("");
  const maxSchedulePicker = useMemo(() => isMaxWebAppClient(), []);
  const scheduleDateRef = useRef<HTMLInputElement>(null);
  const scheduleTimeRef = useRef<HTMLInputElement>(null);
  const [tick, setTick] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<boolean>(false);
  const [messages, setMessages] = useState<MessageDTO[]>([]);
  const [platformChats, setPlatformChats] = useState<MaxPlatformChatDTO[]>([]);
  const [loadingRefs, setLoadingRefs] = useState<boolean>(true);
  const [loadingQueue, setLoadingQueue] = useState<boolean>(true);

  const scheduleTarget = useMemo(
    () => parseScheduleLocal(scheduleDate, scheduleTime),
    [scheduleDate, scheduleTime],
  );

  useEffect(() => {
    if (maxSchedulePicker && !scheduleTime) {
      setScheduleTime("12:00");
    }
  }, [maxSchedulePicker, scheduleTime]);

  // tick раз в секунду — обновление обратного отсчёта до scheduled_at в UI
  useEffect(() => {
    const id = window.setInterval(() => setTick((n) => n + 1), 1000);
    return () => window.clearInterval(id);
  }, []);

  const countdownLabel = useMemo(() => {
    if (!scheduleTarget) return null;
    const now = Date.now();
    const diff = scheduleTarget.getTime() - now;
    if (diff <= SCHEDULE_MIN_FUTURE_MS) return "Время уже прошло";
    return `До отправки: ${formatCountdownRu(diff)}`;
  }, [scheduleTarget, tick]);

  const previewLabel = useMemo(() => {
    if (!scheduleTarget) return "Выберите дату и время";
    return scheduleTarget.toLocaleString("ru-RU", { dateStyle: "long", timeStyle: "short" });
  }, [scheduleTarget]);

  /** Беседы, доступные для постановки в очередь: только присутствующие в каталоге и включенные. */
  const selectablePlatformChats = useMemo(
    () => platformChats.filter((row) => row.in_catalog && row.catalog_is_active === true),
    [platformChats],
  );

  const reload = useCallback(async () => {
    setLoadingQueue(true);
    try {
      const page = await listDeliveriesPage(skip, PAGE_SIZE, "queue");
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
    const poll = () => void reload();
    const id = window.setInterval(poll, 3000);
    return () => window.clearInterval(id);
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
    setSelectedChatIds(new Set(selectablePlatformChats.map((c) => c.max_chat_id)));
  };

  const clearChats = () => {
    setSelectedChatIds(new Set());
  };

  const buildPayload = (): { messagePrimaryKey: number | null; chat_ids: number[] } => {
    const messagePrimaryKey = parsePositiveInt(messageId);
    const chat_ids = normalizeChatIds(selectedChatIds);
    return { messagePrimaryKey, chat_ids };
  };

  const onSendNow = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    const { messagePrimaryKey, chat_ids } = buildPayload();
    const selectionError = validateDeliverySelection(messagePrimaryKey, chat_ids);
    if (selectionError) {
      setError(selectionError);
      return;
    }
    setBusy(true);
    try {
      await sendNow({ message_primary_key: messagePrimaryKey as number, chat_ids });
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
    const selectionError = validateDeliverySelection(messagePrimaryKey, chat_ids);
    if (selectionError) {
      setError(selectionError);
      return;
    }
    const target = parseScheduleLocal(scheduleDate, scheduleTime);
    const scheduleCheck = validateScheduleDate(target);
    if (!scheduleCheck.ok) {
      setError(scheduleCheck.message);
      return;
    }
    const iso = scheduleCheck.iso;
    setBusy(true);
    try {
      await scheduleDelivery({
        message_primary_key: messagePrimaryKey as number,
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
      <PageErrorToast message={error} onDismiss={() => setError(null)} />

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
                    #{m.primary_key}: {formatMessageLabel(m, 72)}
                  </option>
                ))}
              </select>

              <fieldset className="fieldset-plain">
                <legend className="fieldset-legend">
                  Беседы (до {MAX_CHAT_IDS_PER_REQUEST} за запрос)
                </legend>
                {loadingRefs ? (
                  <FieldsetChatsSkeleton />
                ) : selectablePlatformChats.length === 0 ? (
                  <EmptyState
                    title="Нет доступных бесед"
                    hint="Добавьте бота в беседу в MAX и включите её в каталоге на странице «Беседы» — список обновляется автоматически."
                  />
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
                      {selectablePlatformChats.map((row) => (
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
                <button type="submit" className="secondary btn-hover-success" disabled={busy}>
                  Отправить сейчас
                </button>
              </div>
            </form>

            <form onSubmit={onSchedule} className="form--spaced deliveries-schedule-form">
              <div className="schedule-picker">
                <div className="schedule-picker__header">Плановая отправка</div>
                <div
                  className={`schedule-picker__row${maxSchedulePicker ? " schedule-picker__row--stacked" : ""}`}
                >
                  <div className="schedule-picker__field">
                    <span className="schedule-picker__field-label" id="delivery-schedule-date-label">
                      Дата
                    </span>
                    <label
                      className="schedule-picker__control"
                      aria-labelledby="delivery-schedule-date-label"
                      onClick={() => openNativePicker(scheduleDateRef.current)}
                    >
                      <IconCalendar />
                      <input
                        ref={scheduleDateRef}
                        id="delivery-schedule-date"
                        type="date"
                        aria-label="Дата отправки"
                        className="schedule-picker__input"
                        value={scheduleDate}
                        disabled={busy}
                        onChange={(e) => setScheduleDate(e.target.value)}
                        onFocus={onPickerFocusKeepViewport}
                      />
                    </label>
                    {maxSchedulePicker && (
                      <button
                        type="button"
                        className="secondary btn--sm schedule-picker__open-btn"
                        disabled={busy}
                        onClick={() => openNativePicker(scheduleDateRef.current)}
                      >
                        Выбрать дату
                      </button>
                    )}
                  </div>
                  <div className="schedule-picker__field">
                    <span className="schedule-picker__field-label" id="delivery-schedule-time-label">
                      Время
                    </span>
                    {maxSchedulePicker ? (
                      <ScheduleTimeSelect value={scheduleTime} onChange={setScheduleTime} disabled={busy} />
                    ) : (
                      <label
                        className="schedule-picker__control"
                        aria-labelledby="delivery-schedule-time-label"
                        onClick={() => openNativePicker(scheduleTimeRef.current)}
                      >
                        <IconClock />
                        <input
                          ref={scheduleTimeRef}
                          id="delivery-schedule-time"
                          type="time"
                          step={60}
                          aria-label="Время отправки"
                          className="schedule-picker__input"
                          value={scheduleTime}
                          disabled={busy}
                          onChange={(e) => setScheduleTime(e.target.value)}
                          onFocus={onPickerFocusKeepViewport}
                        />
                      </label>
                    )}
                  </div>
                </div>
                <div className="schedule-picker__preview">{previewLabel}</div>
                {scheduleTarget && countdownLabel && (
                  <div
                    className={`schedule-picker__countdown${scheduleTarget.getTime() <= Date.now() + SCHEDULE_MIN_FUTURE_MS ? " schedule-picker__countdown--past" : ""}`}
                  >
                    {countdownLabel}
                  </div>
                )}
              </div>
              <div className="row row--actions">
                <button type="submit" className="secondary btn-hover-success" disabled={busy}>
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
            <div className="deliveries-queue-toolbar" role="toolbar" aria-label="Навигация по очереди">
              <button
                type="button"
                className="secondary btn--sm"
                disabled={busy || skip <= 0}
                onClick={() => setSkip((s) => Math.max(0, s - PAGE_SIZE))}
              >
                Назад
              </button>
              <button
                type="button"
                className="secondary btn--sm"
                disabled={busy || skip + PAGE_SIZE >= total}
                onClick={() => setSkip((s) => s + PAGE_SIZE)}
              >
                Вперёд
              </button>
              <button type="button" className="secondary btn--sm" disabled={busy} onClick={() => void reload()}>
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
                      <th>Время до отправки</th>
                      <th />
                    </tr>
                  </thead>
                  <tbody>
                    {items.map((item) => {
                      const fullMsg = `#${item.message_primary_key}: ${item.text}`;
                      const untilSend = untilSendLabel(item, Date.now());
                      const countdownClass =
                        untilSend.tone === "active"
                          ? "deliveries-queue__countdown"
                          : `deliveries-queue__countdown deliveries-queue__countdown--${untilSend.tone}`;
                      return (
                        <tr key={item.primary_key}>
                          <td className="muted data-table__id">{item.primary_key}</td>
                          <td>
                            <span className={`badge ${deliveryStatusBadgeClass(item.status)}`}>
                              {deliveryStatusLabel(item.status)}
                            </span>
                          </td>
                          <td className="deliveries-queue__message" title={fullMsg}>
                            <span className="deliveries-queue__message-inner">{fullMsg}</span>
                          </td>
                          <td className="deliveries-queue__chat" title={chatDisplayTitle(item)}>
                            <span className="deliveries-queue__chat-inner">{chatDisplayTitle(item)}</span>
                          </td>
                          <td className="data-table__nowrap" title={new Date(item.scheduled_at).toLocaleString("ru-RU")}>
                            <span className={countdownClass} aria-live="polite">
                              {untilSend.text}
                            </span>
                          </td>
                          <td className="data-table__actions">
                            {canCancel(item.status) && (
                              <button
                                type="button"
                                className="secondary btn--sm btn-hover-danger"
                                onClick={() => void onCancel(item.primary_key)}
                              >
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
