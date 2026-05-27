/**
 * Страница «Беседы» — локальный каталог chats (max_chat_id, title, is_active).
 *
 * «Обновить из MAX» — POST /chats/sync-from-max-platform (подтягивает беседы, где есть бот).
 * Редактирование title/is_active не трогает MAX API, только нашу БД.
 */
import { useCallback, useEffect, useState } from "react";

import { ChatDTO, deleteChat, listChats, syncChatsFromMaxPlatform, updateChat } from "@/api/chats";
import { EmptyState } from "@/components/EmptyState";
import { ChatsGridSkeleton } from "@/components/Skeleton";
import { PageErrorToast } from "@/components/PageErrorToast";
import { extractApiError } from "@/lib/errors";
import { useScrollToExpandedElement } from "@/lib/useScrollToExpandedElement";

export function ChatsPage() {
  const [chats, setChats] = useState<ChatDTO[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<boolean>(false);
  const [loadingList, setLoadingList] = useState<boolean>(true);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editTitle, setEditTitle] = useState<string>("");
  const [editActive, setEditActive] = useState<boolean>(true);
  const editingCardRef = useScrollToExpandedElement<HTMLElement>(editingId);

  const reload = useCallback(async () => {
    setLoadingList(true);
    try {
      setChats(await listChats());
    } catch (err: unknown) {
      setError(extractApiError(err) ?? "Не удалось получить список бесед");
    } finally {
      setLoadingList(false);
    }
  }, []);

  useEffect(() => {
    void reload();
  }, [reload]);

  const refreshCatalogFromMax = async () => {
    if (!window.confirm("Будут загружены все беседы, в которые добавлен бот. Продолжить?")) {
      return;
    }
    setError(null);
    setBusy(true);
    try {
      const next = await syncChatsFromMaxPlatform();
      setChats(next);
    } catch (err: unknown) {
      setError(extractApiError(err) ?? "Не удалось обновить список бесед из MAX");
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
      <PageErrorToast message={error} onDismiss={() => setError(null)} />

      <div className="chats-page__toolbar row row--actions-sm">
        <button
          type="button"
          className="btn-sync"
          disabled={busy || loadingList}
          title="Будут загружены все беседы, в которые добавлен бот"
          onClick={() => void refreshCatalogFromMax()}
        >
          {busy ? <span className="btn-sync__skeleton" aria-busy="true" /> : "Обновить список бесед"}
        </button>
      </div>

      <div className="card card--surface">
        <h2 className="page-section-title">Список бесед в каталоге</h2>
        {loadingList ? (
          <ChatsGridSkeleton />
        ) : chats.length === 0 ? (
          <EmptyState
            title="Здесь пока ничего нет"
            hint="Добавьте первую беседу через MAX или обновите список из платформы."
          />
        ) : (
          <div className="chat-card-grid">
            {chats.map((chat) => (
              <article
                key={chat.primary_key}
                ref={editingId === chat.primary_key ? editingCardRef : undefined}
                className={`chat-card${editingId === chat.primary_key ? " chat-card--editing" : ""}`}
              >
                <div className="chat-card__body">
                  {editingId === chat.primary_key ? (
                    <input
                      id={`chat-edit-title-${chat.primary_key}`}
                      className="chat-card__title-input"
                      aria-label={`Подпись беседы max_chat_id ${chat.max_chat_id}`}
                      placeholder="Подпись в панели"
                      value={editTitle}
                      onChange={(event) => setEditTitle(event.target.value)}
                      maxLength={255}
                    />
                  ) : (
                    <h3 className="chat-card__title">{chat.title?.trim() ? chat.title : "Без подписи"}</h3>
                  )}
                  <div className="chat-card__meta">
                    <span className="chat-card__ids" title={`#${chat.primary_key} · ${chat.max_chat_id}`}>
                      #{chat.primary_key}
                      <span className="chat-card__ids-sep" aria-hidden>
                        ·
                      </span>
                      <span className="chat-card__max-id">{chat.max_chat_id}</span>
                    </span>
                    {editingId === chat.primary_key ? (
                      <label className="inline-check chat-card__active-check">
                        <input type="checkbox" checked={editActive} onChange={(event) => setEditActive(event.target.checked)} />
                        Активна
                      </label>
                    ) : (
                      <span className={`pill ${chat.is_active ? "pill--on" : "pill--off"}`}>
                        {chat.is_active ? "Активна" : "Выключена"}
                      </span>
                    )}
                  </div>
                </div>
                <footer className="chat-card__footer">
                  {editingId === chat.primary_key ? (
                    <div className="row chat-card__actions">
                      <button
                        type="button"
                        className="secondary btn-hover-success"
                        disabled={busy}
                        onClick={() => void saveEdit(chat.primary_key)}
                      >
                        Сохранить
                      </button>
                      <button type="button" className="secondary btn-hover-danger" disabled={busy} onClick={cancelEdit}>
                        Отмена
                      </button>
                    </div>
                  ) : (
                    <div className="row chat-card__actions">
                      <button type="button" className="secondary btn-hover-warning" disabled={busy} onClick={() => startEdit(chat)}>
                        Изменить
                      </button>
                      <button type="button" className="secondary btn-hover-danger" disabled={busy} onClick={() => void remove(chat)}>
                        Удалить
                      </button>
                    </div>
                  )}
                </footer>
              </article>
            ))}
          </div>
        )}
      </div>
    </>
  );
}
