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
