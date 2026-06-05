/**
 * Страница «Беседы» — локальный каталог chats (max_chat_id, title, is_active).
 *
 * Список наполняется автоматически: страница периодически вызывает sync-catalog
 * (подтягивает беседы MAX, где состоит бот) без ручной кнопки.
 * «Удалить» выводит бота из беседы в MAX — беседа вернётся только при ручном
 * повторном добавлении бота. Редактирование title/is_active меняет только нашу БД.
 */
import { useCallback, useEffect, useState } from "react";

import { ChatDTO, deleteChat, listChats, syncChatsCatalog, updateChat } from "@/api/chats";
import { EmptyState } from "@/components/EmptyState";
import { ChatsGridSkeleton } from "@/components/Skeleton";
import { PageErrorToast } from "@/components/PageErrorToast";
import { confirmUserAction } from "@/lib/confirmUserAction";
import { extractApiError } from "@/lib/errors";
import { useScrollToExpandedElement } from "@/lib/useScrollToExpandedElement";

export function ChatsPage() {
  const [chats, setChats] = useState<ChatDTO[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<boolean>(false);
  const [loadingList, setLoadingList] = useState<boolean>(true);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [deletingId, setDeletingId] = useState<number | null>(null);
  const [editTitle, setEditTitle] = useState<string>("");
  const [editActive, setEditActive] = useState<boolean>(true);
  const editingCardRef = useScrollToExpandedElement<HTMLElement>(editingId);

  const CATALOG_POLL_MS = 3000;

  const refreshCatalog = useCallback(async (options?: { silent?: boolean }) => {
    const silent = options?.silent ?? false;
    if (!silent) {
      setLoadingList(true);
    }
    try {
      setChats(await syncChatsCatalog());
    } catch (err: unknown) {
      if (!silent) {
        setError(extractApiError(err) ?? "Не удалось обновить список бесед");
      }
    } finally {
      if (!silent) {
        setLoadingList(false);
      }
    }
  }, []);

  const reload = useCallback(async (options?: { silent?: boolean }) => {
    const silent = options?.silent ?? false;
    if (!silent) {
      setLoadingList(true);
    }
    try {
      setChats(await listChats());
    } catch (err: unknown) {
      if (!silent) {
        setError(extractApiError(err) ?? "Не удалось получить список бесед");
      }
    } finally {
      if (!silent) {
        setLoadingList(false);
      }
    }
  }, []);

  useEffect(() => {
    void refreshCatalog();
  }, [refreshCatalog]);

  // Синхронизация с MAX: новая беседа появляется в списке в течение нескольких секунд.
  useEffect(() => {
    const tick = () => {
      if (editingId !== null || busy) return;
      void refreshCatalog({ silent: true });
    };
    const id = window.setInterval(tick, CATALOG_POLL_MS);
    const onVisible = () => {
      if (document.visibilityState === "visible") {
        tick();
      }
    };
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      window.clearInterval(id);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [editingId, busy, refreshCatalog]);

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

  const removeFromList = (primaryKey: number) => {
    setChats((prev) => prev.filter((item) => item.primary_key !== primaryKey));
  };

  const remove = async (chat: ChatDTO) => {
    const label = chat.title?.trim() ? chat.title : `max_chat_id=${chat.max_chat_id}`;
    if (
      !confirmUserAction(
        `Удалить беседу «${label}»? Бот выйдет из неё в MAX. ` +
          "Беседа появится снова, только если добавить бота в группу вручную.",
      )
    ) {
      return;
    }
    setError(null);
    setBusy(true);
    setDeletingId(chat.primary_key);
    try {
      await deleteChat(chat.primary_key);
      if (editingId === chat.primary_key) {
        cancelEdit();
      }
      removeFromList(chat.primary_key);
      void refreshCatalog({ silent: true });
    } catch (err: unknown) {
      const detail = extractApiError(err);
      const status =
        typeof err === "object" && err !== null && "response" in err
          ? (err as { response?: { status?: number } }).response?.status
          : undefined;
      if (status === 404 || detail === "Chat not found" || detail === "Беседа не найдена") {
        if (editingId === chat.primary_key) {
          cancelEdit();
        }
        removeFromList(chat.primary_key);
        void refreshCatalog({ silent: true });
        return;
      }
      setError(detail ?? "Не удалось удалить");
    } finally {
      setBusy(false);
      setDeletingId(null);
    }
  };

  return (
    <>
      <PageErrorToast message={error} onDismiss={() => setError(null)} />

      <div className="card card--surface">
        <h2 className="page-section-title">Список бесед в каталоге</h2>
        {loadingList ? (
          <ChatsGridSkeleton />
        ) : chats.length === 0 ? (
          <EmptyState
            title="Здесь пока ничего нет"
            hint="Добавьте бота в беседу в MAX — она появится в списке автоматически."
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
                      <button
                        type="button"
                        className="secondary btn-hover-danger"
                        disabled={busy || deletingId === chat.primary_key}
                        onClick={() => void remove(chat)}
                      >
                        {deletingId === chat.primary_key ? "Удаление…" : "Удалить"}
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
