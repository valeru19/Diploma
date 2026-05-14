import { useCallback, useEffect, useState, type FormEvent } from "react";

import { MessageDTO, createMessage, deleteMessage, listMessages, updateMessage } from "@/api/messages";
import { useAuth } from "@/auth/AuthContext";
import { EmptyState } from "@/components/EmptyState";
import { TableRowsSkeleton } from "@/components/Skeleton";
import { extractApiError } from "@/lib/errors";
import { readUserPrimaryKeyFromAccessToken } from "@/lib/jwt";

export function MessagesPage() {
  const { token } = useAuth();
  const authorPk = readUserPrimaryKeyFromAccessToken(token);

  const [messages, setMessages] = useState<MessageDTO[]>([]);
  const [text, setText] = useState<string>("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<boolean>(false);
  const [loadingList, setLoadingList] = useState<boolean>(true);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editingText, setEditingText] = useState<string>("");

  const reload = useCallback(async () => {
    setLoadingList(true);
    try {
      setMessages(await listMessages());
    } catch (err: unknown) {
      setError(extractApiError(err) ?? "Не удалось получить список сообщений");
    } finally {
      setLoadingList(false);
    }
  }, []);

  useEffect(() => {
    void reload();
  }, [reload]);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    setBusy(true);
    try {
      await createMessage({
        text: text.trim(),
        author_primary_key: authorPk ?? undefined,
      });
      setText("");
      await reload();
    } catch (err: unknown) {
      setError(extractApiError(err) ?? "Не удалось создать сообщение");
    } finally {
      setBusy(false);
    }
  };

  const startEdit = (message: MessageDTO) => {
    setEditingId(message.primary_key);
    setEditingText(message.text);
    setError(null);
  };

  const cancelEdit = () => {
    setEditingId(null);
    setEditingText("");
  };

  const saveEdit = async (primaryKey: number) => {
    setError(null);
    setBusy(true);
    try {
      await updateMessage(primaryKey, editingText.trim());
      cancelEdit();
      await reload();
    } catch (err: unknown) {
      setError(extractApiError(err) ?? "Не удалось сохранить изменения");
    } finally {
      setBusy(false);
    }
  };

  const remove = async (primaryKey: number) => {
    if (!window.confirm(`Удалить сообщение #${primaryKey}? Нельзя удалить, если оно в очереди доставки.`)) {
      return;
    }
    setError(null);
    setBusy(true);
    try {
      await deleteMessage(primaryKey);
      await reload();
    } catch (err: unknown) {
      setError(extractApiError(err) ?? "Не удалось удалить");
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      {error && (
        <div className="card card--flash-error">
          <div className="error">{error}</div>
          <div className="row row--actions-sm">
            <button type="button" className="secondary" onClick={() => setError(null)}>
              Закрыть
            </button>
          </div>
        </div>
      )}
      <div className="card card--surface">
        <h2 className="page-section-title">Новое сообщение</h2>
        <form onSubmit={submit}>
          <textarea
            id="message-text"
            aria-label="Текст нового сообщения"
            placeholder="Текст сообщения"
            value={text}
            onChange={(event) => setText(event.target.value)}
            maxLength={4000}
          />
          <div className="row row--actions">
            <button type="submit" disabled={busy || !text.trim() || authorPk === null}>
              {busy ? <span className="btn-sync__skeleton" aria-busy="true" /> : "Создать"}
            </button>
          </div>
        </form>
      </div>

      <div className="card card--surface messages-list-card">
        <h2 className="page-section-title">Сообщения</h2>
        {loadingList ? (
          <TableRowsSkeleton rows={6} />
        ) : messages.length === 0 ? (
          <EmptyState title="Сообщений пока нет" hint="Создайте первое сообщение — оно появится в этом списке." />
        ) : (
          <div className="table-wrap table-wrap--wide">
            <table className="data-table data-table--rows-hover">
              <thead>
                <tr>
                  <th>Id</th>
                  <th>Текст</th>
                  <th>Автор</th>
                  <th />
                </tr>
              </thead>
            <tbody>
              {messages.map((message) => (
                <tr key={message.primary_key}>
                  <td className="muted data-table__id">#{message.primary_key}</td>
                  <td>
                    {editingId === message.primary_key ? (
                      <textarea
                        id={`message-edit-${message.primary_key}`}
                        aria-label="Редактирование текста сообщения"
                        value={editingText}
                        onChange={(event) => setEditingText(event.target.value)}
                        maxLength={4000}
                        rows={3}
                        className="data-table__edit-text"
                      />
                    ) : (
                      <span className="data-table__text">{message.text}</span>
                    )}
                  </td>
                  <td className="muted">{message.author_primary_key ?? "—"}</td>
                  <td className="data-table__actions">
                    {editingId === message.primary_key ? (
                      <div className="row">
                        <button type="button" disabled={busy || !editingText.trim()} onClick={() => void saveEdit(message.primary_key)}>
                          Сохранить
                        </button>
                        <button type="button" className="secondary" disabled={busy} onClick={cancelEdit}>
                          Отмена
                        </button>
                      </div>
                    ) : (
                      <div className="row">
                        <button type="button" className="secondary" disabled={busy} onClick={() => startEdit(message)}>
                          Изменить
                        </button>
                        <button type="button" className="secondary" disabled={busy} onClick={() => void remove(message.primary_key)}>
                          Удалить
                        </button>
                      </div>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          </div>
        )}
      </div>
    </>
  );
}
