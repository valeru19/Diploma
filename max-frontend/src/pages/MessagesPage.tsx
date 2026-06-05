/**
 * Страница «Сообщения» — каталог текстов и вложений для рассылок.
 *
 * Сценарии:
 * 1. Создание: форма + MediaAttachmentPicker → resolveMediaAssetIds → POST /messages.
 * 2. Список: GET /messages, inline-редактирование строки таблицы.
 * 3. Удаление: только автор (author_primary_key) или admin (is_admin из сессии).
 *
 * Вложения не грузятся при выборе файла — только по submit (см. uploadMessageMedia.ts).
 */
import { useCallback, useEffect, useState, type FormEvent } from "react";

import {
  MessageDTO,
  createMessage,
  deleteMessage,
  listMessages,
  updateMessage,
} from "@/api/messages";
import { useAuth } from "@/auth/AuthContext";
import { MediaAttachmentPicker, type MediaPickerItem } from "@/components/MediaAttachmentPicker";
import { MediaKindIcon } from "@/components/MediaKindIcon";
import { EmptyState } from "@/components/EmptyState";
import { PageErrorToast } from "@/components/PageErrorToast";
import { TableRowsSkeleton } from "@/components/Skeleton";
import { confirmUserAction } from "@/lib/confirmUserAction";
import { extractApiError } from "@/lib/errors";
import { formatMessageLabel } from "@/lib/messageDisplay";
import { mediaItemsFromMessage, resolveMediaAssetIds } from "@/lib/uploadMessageMedia";
import { mediaKindLabel } from "@/lib/mediaLimits";
import { useScrollToExpandedElement } from "@/lib/useScrollToExpandedElement";

/** Компактный список вложений в колонке таблицы (режим просмотра). */
function MediaSummary({ message }: { message: MessageDTO }) {
  if (!message.media_assets?.length) {
    return <span className="muted">—</span>;
  }
  return (
    <ul className="media-file-list media-file-list--inline">
      {message.media_assets.map((asset) => (
        <li key={asset.primary_key} className="media-file-list__item media-file-list__item--compact">
          <span className="media-file-list__icon">
            <MediaKindIcon kind={asset.max_upload_type} size={16} />
          </span>
          <span className="media-file-list__name" title={asset.original_filename}>
            {asset.original_filename}
          </span>
          <span className="media-file-list__meta">{mediaKindLabel(asset.max_upload_type)}</span>
        </li>
      ))}
    </ul>
  );
}

export function MessagesPage() {
  const { session } = useAuth();
  const authorPk = session?.user_primary_key ?? null;
  const isAdmin = Boolean(session?.is_admin);

  /** Правило совпадает с MessageDeleteForbiddenException на бэкенде. */
  const canDeleteMessage = (message: MessageDTO) =>
    isAdmin || (authorPk !== null && message.author_primary_key === authorPk);

  // --- state: список и форма создания ---
  const [messages, setMessages] = useState<MessageDTO[]>([]);
  const [text, setText] = useState<string>("");
  const [createMedia, setCreateMedia] = useState<MediaPickerItem[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<boolean>(false);
  const [loadingList, setLoadingList] = useState<boolean>(true);
  // --- state: inline-редактирование одной строки ---
  const [editingId, setEditingId] = useState<number | null>(null);
  const [deletingId, setDeletingId] = useState<number | null>(null);
  const [editingText, setEditingText] = useState<string>("");
  const [editingMedia, setEditingMedia] = useState<MediaPickerItem[]>([]);
  const editingRowRef = useScrollToExpandedElement<HTMLTableRowElement>(editingId);

  const reload = useCallback(async (options?: { silent?: boolean }) => {
    const silent = options?.silent ?? false;
    if (!silent) {
      setLoadingList(true);
    }
    try {
      setMessages(await listMessages());
    } catch (err: unknown) {
      if (!silent) {
        setError(extractApiError(err) ?? "Не удалось получить список сообщений");
      }
    } finally {
      if (!silent) {
        setLoadingList(false);
      }
    }
  }, []);

  useEffect(() => {
    void reload();
  }, [reload]);

  /** Нужен автор из сессии; контент — текст и/или хотя бы одно вложение (как на API). */
  const canSubmitCreate = authorPk !== null && (text.trim().length > 0 || createMedia.length > 0);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (!canSubmitCreate) return;
    setError(null);
    setBusy(true);
    try {
      const media_asset_ids = await resolveMediaAssetIds(createMedia);
      await createMessage({
        text: text.trim(),
        author_primary_key: authorPk ?? undefined,
        media_asset_ids,
      });
      setText("");
      setCreateMedia([]);
      await reload();
    } catch (err: unknown) {
      setError(
        extractApiError(err) ??
          (err instanceof Error ? err.message : null) ??
          "Не удалось создать сообщение",
      );
    } finally {
      setBusy(false);
    }
  };

  /** Переводит строку в режим редактора; вложения с сервера → MediaPickerItem с uploaded. */
  const startEdit = (message: MessageDTO) => {
    setEditingId(message.primary_key);
    setEditingText(message.text);
    setEditingMedia(mediaItemsFromMessage(message.media_assets ?? []));
    setError(null);
  };

  const cancelEdit = () => {
    setEditingId(null);
    setEditingText("");
    setEditingMedia([]);
  };

  const canSaveEdit =
    editingId !== null && (editingText.trim().length > 0 || editingMedia.length > 0);

  const tableEditMode = editingId !== null;

  const saveEdit = async (primaryKey: number) => {
    if (!canSaveEdit) return;
    setError(null);
    setBusy(true);
    try {
      const media_asset_ids = await resolveMediaAssetIds(editingMedia);
      await updateMessage(primaryKey, {
        text: editingText.trim(),
        media_asset_ids,
      });
      cancelEdit();
      await reload();
    } catch (err: unknown) {
      setError(extractApiError(err) ?? "Не удалось сохранить изменения");
    } finally {
      setBusy(false);
    }
  };

  const removeFromList = (primaryKey: number) => {
    setMessages((prev) => prev.filter((item) => item.primary_key !== primaryKey));
  };

  const remove = async (primaryKey: number) => {
    if (!confirmUserAction(`Удалить сообщение #${primaryKey}?`)) {
      return;
    }
    setError(null);
    setBusy(true);
    setDeletingId(primaryKey);
    try {
      await deleteMessage(primaryKey);
      if (editingId === primaryKey) {
        cancelEdit();
      }
      removeFromList(primaryKey);
      void reload({ silent: true });
    } catch (err: unknown) {
      const detail = extractApiError(err);
      const status =
        typeof err === "object" && err !== null && "response" in err
          ? (err as { response?: { status?: number } }).response?.status
          : undefined;
      if (status === 404 || detail === "Message not found" || detail === "Сообщение не найдено") {
        if (editingId === primaryKey) {
          cancelEdit();
        }
        removeFromList(primaryKey);
        void reload({ silent: true });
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
        <h2 className="page-section-title">Новое сообщение</h2>
        <form onSubmit={submit}>
          <textarea
            id="message-text"
            aria-label="Текст нового сообщения"
            placeholder="Текст сообщения (необязательно, если есть вложения)"
            value={text}
            onChange={(event) => setText(event.target.value)}
            maxLength={4000}
          />
          <MediaAttachmentPicker
            items={createMedia}
            onChange={setCreateMedia}
            disabled={busy}
            onValidationError={setError}
          />
          <div className="row row--actions">
            <button type="submit" className="secondary btn-hover-success" disabled={busy || !canSubmitCreate}>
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
          <div className="table-wrap table-wrap--messages">
            <table className="data-table data-table--rows-hover data-table--messages-list">
              <thead>
                <tr>
                  <th>Id</th>
                  <th colSpan={tableEditMode ? 2 : 1}>Содержимое</th>
                  {!tableEditMode && <th>Вложения</th>}
                  <th>Автор</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {messages.map((message) => (
                  <tr
                    key={message.primary_key}
                    ref={editingId === message.primary_key ? editingRowRef : undefined}
                    className={editingId === message.primary_key ? "data-table__row--editing" : undefined}
                  >
                    <td className="muted data-table__id" data-label="Id">
                      #{message.primary_key}
                    </td>
                    {editingId === message.primary_key ? (
                      <td colSpan={2} className="messages-table__edit-cell" data-label="Содержимое">
                        <div className="message-edit-stack">
                          <textarea
                            id={`message-edit-${message.primary_key}`}
                            aria-label="Редактирование текста сообщения"
                            value={editingText}
                            onChange={(event) => setEditingText(event.target.value)}
                            maxLength={4000}
                            rows={3}
                            className="data-table__edit-text"
                            placeholder="Текст (необязательно при вложениях)"
                          />
                          <MediaAttachmentPicker
                            items={editingMedia}
                            onChange={setEditingMedia}
                            disabled={busy}
                            compact
                            onValidationError={setError}
                          />
                        </div>
                      </td>
                    ) : tableEditMode ? (
                      <td colSpan={2} className="messages-table__view-cell" data-label="Содержимое">
                        <span className="data-table__text">{formatMessageLabel(message)}</span>
                        {message.media_assets?.length ? (
                          <div className="messages-table__media-inline">
                            <MediaSummary message={message} />
                          </div>
                        ) : null}
                      </td>
                    ) : (
                      <>
                        <td data-label="Содержимое">
                          <span className="data-table__text">{formatMessageLabel(message)}</span>
                        </td>
                        <td className="messages-table__media" data-label="Вложения">
                          <MediaSummary message={message} />
                        </td>
                      </>
                    )}
                    <td className="muted" data-label="Автор">
                      {message.author_primary_key ?? "—"}
                    </td>
                    <td className="data-table__actions">
                      {editingId === message.primary_key ? (
                        <div className="row" role="group" aria-label="Действия с сообщением">
                          <button
                            type="button"
                            className="secondary btn-hover-success"
                            disabled={busy || !canSaveEdit}
                            onClick={() => void saveEdit(message.primary_key)}
                          >
                            Сохранить
                          </button>
                          <button type="button" className="secondary btn-hover-danger" disabled={busy} onClick={cancelEdit}>
                            Отмена
                          </button>
                        </div>
                      ) : (
                        <div className="row" role="group" aria-label="Действия с сообщением">
                          <button
                            type="button"
                            className="secondary btn-hover-warning"
                            disabled={busy}
                            onClick={() => startEdit(message)}
                          >
                            Изменить
                          </button>
                          {canDeleteMessage(message) ? (
                            <button
                              type="button"
                              className="secondary btn-hover-danger"
                              disabled={busy || deletingId === message.primary_key}
                              onClick={() => void remove(message.primary_key)}
                            >
                              {deletingId === message.primary_key ? "Удаление…" : "Удалить"}
                            </button>
                          ) : (
                            <span className="muted data-table__hint" title="Удалять может только автор или администратор">
                              —
                            </span>
                          )}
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
