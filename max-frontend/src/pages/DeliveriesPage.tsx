import { useCallback, useEffect, useState, type FormEvent } from "react";

import {
  DeliveryQueueItemDTO,
  cancelDelivery,
  listDeliveriesPage,
  scheduleDelivery,
  sendNow,
} from "@/api/deliveries";
import { extractApiError } from "@/lib/errors";

const PAGE_SIZE = 25;

export function DeliveriesPage() {
  const [items, setItems] = useState<DeliveryQueueItemDTO[]>([]);
  const [total, setTotal] = useState<number>(0);
  const [skip, setSkip] = useState<number>(0);
  const [messageId, setMessageId] = useState<string>("");
  const [chatIds, setChatIds] = useState<string>("");
  const [scheduledAt, setScheduledAt] = useState<string>("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<boolean>(false);

  const reload = useCallback(async () => {
    try {
      const page = await listDeliveriesPage(skip, PAGE_SIZE);
      setItems(page.items);
      setTotal(page.total);
    } catch (err: unknown) {
      setError(extractApiError(err) ?? "Не удалось получить очередь доставки");
    }
  }, [skip]);

  useEffect(() => {
    void reload();
  }, [reload]);

  const parseChatIds = (raw: string): number[] =>
    raw
      .split(/[\s,;]+/)
      .map((s) => s.trim())
      .filter(Boolean)
      .map((value) => Number.parseInt(value, 10))
      .filter((value) => !Number.isNaN(value));

  const buildPayload = () => {
    const messagePrimaryKey = Number.parseInt(messageId, 10);
    const chat_ids = parseChatIds(chatIds);
    return { messagePrimaryKey, chat_ids };
  };

  const onSendNow = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    const { messagePrimaryKey, chat_ids } = buildPayload();
    if (Number.isNaN(messagePrimaryKey) || chat_ids.length === 0) {
      setError("Укажите ID сообщения и хотя бы один max_chat_id (внешний ID чата в MAX)");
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
    if (Number.isNaN(messagePrimaryKey) || chat_ids.length === 0 || !scheduledAt) {
      setError("Укажите ID сообщения, max_chat_id и время отправки");
      return;
    }
    const iso = new Date(scheduledAt).toISOString();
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
      <div className="card">
        <h2>Поставить в очередь доставки</h2>
        <p className="muted">
          В поле «чаты» указывайте внешние <strong>max_chat_id</strong> из MAX (те же числа, что при регистрации беседы), через запятую или пробел.
        </p>
        <form onSubmit={onSendNow}>
          <label htmlFor="delivery-message-id">ID сообщения (primary_key из раздела «Сообщения»)</label>
          <input
            id="delivery-message-id"
            placeholder="например, 1"
            value={messageId}
            onChange={(event) => setMessageId(event.target.value)}
            inputMode="numeric"
          />
          <label htmlFor="delivery-chat-ids">max_chat_id целей</label>
          <input
            id="delivery-chat-ids"
            placeholder="-1001234567890, -1001234567891"
            value={chatIds}
            onChange={(event) => setChatIds(event.target.value)}
          />
          <div className="row row--actions">
            <button type="submit" disabled={busy}>
              Отправить сейчас
            </button>
          </div>
        </form>
        <form onSubmit={onSchedule} className="form--spaced">
          <label htmlFor="delivery-scheduled-at">Запланировать на (локальное время браузера)</label>
          <input
            id="delivery-scheduled-at"
            type="datetime-local"
            value={scheduledAt}
            onChange={(event) => setScheduledAt(event.target.value)}
          />
          <div className="row row--actions">
            <button type="submit" disabled={busy}>
              Запланировать
            </button>
          </div>
        </form>
        {error && <div className="error">{error}</div>}
      </div>

      <div className="card">
        <div className="card__head">
          <h2 className="card__title">Очередь доставки</h2>
          <span className="muted">
            Всего: {total} · страница {currentPage} / {totalPages}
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
        {items.length === 0 ? (
          <p className="muted">На этой странице нет записей.</p>
        ) : (
          <table className="data-table data-table--compact">
            <thead>
              <tr>
                <th>#</th>
                <th>Статус</th>
                <th>Сообщение</th>
                <th>max_chat_id</th>
                <th>План</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {items.map((item) => (
                <tr key={item.primary_key}>
                  <td className="muted">{item.primary_key}</td>
                  <td>
                    <span className="badge">{item.status}</span>
                    <span className="muted"> ×{item.attempts}</span>
                  </td>
                  <td className="data-table__clip" title={item.text}>
                    #{item.message_primary_key}: {item.text}
                  </td>
                  <td>{item.max_chat_id}</td>
                  <td className="muted data-table__nowrap">{new Date(item.scheduled_at).toLocaleString()}</td>
                  <td className="data-table__actions">
                    {canCancel(item.status) && (
                      <button type="button" className="secondary" onClick={() => void onCancel(item.primary_key)}>
                        Отменить
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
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
    </>
  );
}
