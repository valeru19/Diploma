/** Короткий превью-текст для подписей к ID сообщения в формах. */
export function messagePreview(text: string, maxChars = 56): string {
  const t = text.replace(/\s+/g, " ").trim();
  if (t.length <= maxChars) return t;
  return `${t.slice(0, maxChars - 1)}…`;
}
