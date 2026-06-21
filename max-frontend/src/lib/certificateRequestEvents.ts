/** Имя события: заявки на справки изменились (создание, смена статуса, перезагрузка списка). */
export const CERTIFICATE_REQUESTS_CHANGED_EVENT = "certificate-requests-changed";

/** Сигнализирует хукам бейджа в шапке пересчитать счётчики без общего React-контекста. */
export function notifyCertificateRequestsChanged(): void {
  window.dispatchEvent(new Event(CERTIFICATE_REQUESTS_CHANGED_EVENT));
}
