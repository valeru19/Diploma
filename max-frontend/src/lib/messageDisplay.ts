/**
 * Форматирование Message для UI (select, таблицы), без привязки к React.
 */
import type { MessageDTO } from "@/api/messages";

import { messagePreview } from "@/lib/text";

/** Подпись сообщения в select и таблицах. */
export function formatMessageLabel(message: MessageDTO, maxTextLen = 56): string {
  const parts: string[] = [];
  if (message.text.trim()) {
    parts.push(messagePreview(message.text, maxTextLen));
  }
  const mediaCount = message.media_assets?.length ?? (message.media_asset_id != null ? 1 : 0);
  if (mediaCount > 0) {
    parts.push(mediaCount === 1 ? "1 вложение" : `${mediaCount} вложения`);
  }
  if (parts.length === 0) {
    return "—";
  }
  return parts.join(" · ");
}

/** Подпись в истории отправки: только текст и имена файлов из API, без #id. */
export function formatHistoryMessageLabel(text: string, maxLen = 120): string {
  const preview = messagePreview(text, maxLen);
  return preview.length > 0 ? preview : "—";
}
