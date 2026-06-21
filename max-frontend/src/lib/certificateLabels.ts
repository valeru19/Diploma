/**
 * Подписи, форматирование и CSS-классы карточек заявок на справки.
 * Единый источник русских текстов для студента и деканата.
 */
export const CERTIFICATE_STATUS_LABEL: Record<string, string> = {
  accepted: "Принята",
  in_progress: "В работе",
  ready: "Готова к выдаче",
  issued: "Выдана",
  cancelled: "Отменена",
};

/** Код вида «Справка с места учебы» в каталоге. */
export const STUDY_PLACE_CERTIFICATE_CODE = "study_place";

const STUDY_PLACE_FORM_LABEL: Record<string, string> = {
  standard: "Обычная",
  extended_military: "Расширенная",
};

/** Модификаторы заливки карточки по статусу (issued и прочие — без модификатора). */
const CERTIFICATE_REQUEST_STATUS_CARD_CLASS: Record<string, string> = {
  accepted: "card--cert-request--accepted",
  in_progress: "card--cert-request--in-progress",
  ready: "card--cert-request--ready",
};

/** Следующий статус при обработке заявки сотрудником деканата. */
export const CERTIFICATE_DEAN_NEXT_STATUS: Record<string, string | null> = {
  accepted: "in_progress",
  in_progress: "ready",
  ready: "issued",
};

export function certificateDeanNextStatus(status: string): string | null {
  return CERTIFICATE_DEAN_NEXT_STATUS[status] ?? null;
}

export function certificateStatusLabel(status: string): string {
  return CERTIFICATE_STATUS_LABEL[status] ?? status;
}

export function certificateRequestCardClass(status: string): string {
  const statusClass = CERTIFICATE_REQUEST_STATUS_CARD_CLASS[status];
  return statusClass
    ? `card card--list-item card--cert-request ${statusClass}`
    : "card card--list-item card--cert-request";
}

/** Для «Справки с места учебы»: обычная или расширенная форма. */
export function formatStudyPlaceFormLabel(item: {
  certificate_type_code: string;
  variant_code?: string | null;
  variant_title?: string | null;
}): string | null {
  if (item.certificate_type_code !== STUDY_PLACE_CERTIFICATE_CODE || !item.variant_code) {
    return null;
  }
  return STUDY_PLACE_FORM_LABEL[item.variant_code] ?? item.variant_title ?? null;
}

export function formatCopiesCount(count: number): string {
  const abs = Math.abs(count) % 100;
  const last = abs % 10;
  if (abs > 10 && abs < 20) return `${count} экземпляров`;
  if (last === 1) return `${count} экземпляр`;
  if (last >= 2 && last <= 4) return `${count} экземпляра`;
  return `${count} экземпляров`;
}

export function formatSubmittedAt(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString("ru-RU");
}
