import { useCallback, useEffect, useState, type FormEvent } from "react";

import { ChatDTO, createChat, deleteChat, listChats, updateChat } from "@/api/chats";
import { extractApiError } from "@/lib/errors";

export function ChatsPage() {
  const [chats, setChats] = useState<ChatDTO[]>([]);
  const [maxChatId, setMaxChatId] = useState<string>("");
  const [title, setTitle] = useState<string>("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<boolean>(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editTitle, setEditTitle] = useState<string>("");
  const [editActive, setEditActive] = useState<boolean>(true);

  const reload = useCallback(async () => {
    try {
      setChats(await listChats());
    } catch (err: unknown) {
      setError(extractApiError(err) ?? "Не удалось получить список бесед");
    }
  }, []);

  useEffect(() => {
    void reload();
  }, [reload]);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    const id = Number.parseInt(maxChatId, 10);
    if (Number.isNaN(id)) {
      setError("max_chat_id должен быть числом (внешний ID чата в MAX)");
      return;
    }
    setBusy(true);
    try {
      await createChat({ max_chat_id: id, title: title.trim() || undefined });
      setMaxChatId("");
      setTitle("");
      await reload();
    } catch (err: unknown) {
      setError(extractApiError(err) ?? "Не удалось создать беседу");
    } finally {
      setBusy(false);
    }
  };

  const startEdit = (chat: ChatDTO) => {
    setEditingId(chat.primary_key);
    setEditTitle(chat.title ?? "");
    setEditActive(chat.is_active);
    setError(null);
  };

  const cancelEdit = () => {
    setEditingId(null);
  };

  const saveEdit = async (primaryKey: number) => {
    setError(null);
    setBusy(true);
    try {
      await updateChat(primaryKey, {
        title: editTitle.trim(),
        is_active: editActive,
      });
      cancelEdit();
      await reload();
    } catch (err: unknown) {
      setError(extractApiError(err) ?? "Не удалось сохранить");
    } finally {
      setBusy(false);
    }
  };

  const remove = async (chat: ChatDTO) => {
    if (!window.confirm(`Удалить беседу max_chat_id=${chat.max_chat_id} из каталога?`)) {
      return;
    }
    setError(null);
    setBusy(true);
    try {
      await deleteChat(chat.primary_key);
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
      <div className="card">
        <h2>Добавить беседу (группу)</h2>
        <p className="muted">max_chat_id — внешний идентификатор чата в MAX; он же используется в очереди доставки.</p>
        <form onSubmit={submit}>
          <label htmlFor="chat-max-id">max_chat_id</label>
          <input
            id="chat-max-id"
            placeholder="например, -1234567890123"
            value={maxChatId}
            onChange={(event) => setMaxChatId(event.target.value)}
            inputMode="numeric"
          />
          <label htmlFor="chat-title">Название (необязательно)</label>
          <input
            id="chat-title"
            placeholder="название для админки"
            value={title}
            onChange={(event) => setTitle(event.target.value)}
          />
          <div className="row row--actions">
            <button type="submit" disabled={busy || !maxChatId}>
              {busy ? "Сохраняем..." : "Добавить"}
            </button>
          </div>
        </form>
      </div>

      <div className="card">
        <h2>Список бесед</h2>
        {chats.length === 0 ? (
          <p className="muted">Беседы пока не зарегистрированы.</p>
        ) : (
          <table className="data-table">
            <thead>
              <tr>
                <th>ID</th>
                <th>max_chat_id</th>
                <th>Название</th>
                <th>Статус</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {chats.map((chat) => (
                <tr key={chat.primary_key}>
                  <td className="muted">#{chat.primary_key}</td>
                  <td>{chat.max_chat_id}</td>
                  <td>
                    {editingId === chat.primary_key ? (
                      <input
                        id={`chat-edit-title-${chat.primary_key}`}
                        aria-label={`Название беседы max_chat_id ${chat.max_chat_id}`}
                        placeholder="Название для админки"
                        value={editTitle}
                        onChange={(event) => setEditTitle(event.target.value)}
                        maxLength={255}
                      />
                    ) : (
                      chat.title ?? "—"
                    )}
                  </td>
                  <td>
                    {editingId === chat.primary_key ? (
                      <label className="inline-check">
                        <input type="checkbox" checked={editActive} onChange={(event) => setEditActive(event.target.checked)} />
                        активна
                      </label>
                    ) : (
                      <span className="badge">{chat.is_active ? "активна" : "выключена"}</span>
                    )}
                  </td>
                  <td className="data-table__actions">
                    {editingId === chat.primary_key ? (
                      <div className="row">
                        <button type="button" disabled={busy} onClick={() => void saveEdit(chat.primary_key)}>
                          Сохранить
                        </button>
                        <button type="button" className="secondary" disabled={busy} onClick={cancelEdit}>
                          Отмена
                        </button>
                      </div>
                    ) : (
                      <div className="row">
                        <button type="button" className="secondary" disabled={busy} onClick={() => startEdit(chat)}>
                          Изменить
                        </button>
                        <button type="button" className="secondary" disabled={busy} onClick={() => void remove(chat)}>
                          Удалить
                        </button>
                      </div>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </>
  );
}
