/**
 * Карточка заявки на справку — общий UI для деканата и студента.
 * Заливка по статусу задаётся в `certificateRequestCardClass()` (`lib/certificateLabels.ts`).
 */
import type { ReactNode } from "react";

import type { CertificateRequest } from "@/api/certificates";
import {
  certificateRequestCardClass,
  certificateStatusLabel,
  formatCopiesCount,
  formatStudyPlaceFormLabel,
  formatSubmittedAt,
} from "@/lib/certificateLabels";

type CertificateRequestCardProps = {
  item: CertificateRequest;
  /** Блок действий деканата (кнопка смены статуса). */
  actions?: ReactNode;
  /** Показать дату подачи (контур студента). */
  showSubmittedAt?: boolean;
};

export function CertificateRequestCard({
  item,
  actions,
  showSubmittedAt = false,
}: CertificateRequestCardProps) {
  const studyFormLabel = formatStudyPlaceFormLabel(item);

  return (
    <article className={certificateRequestCardClass(item.status)}>
      <h3>{item.certificate_type_title}</h3>
      {studyFormLabel && <p className="muted">Форма: {studyFormLabel}</p>}
      {!showSubmittedAt && (item.student_full_name || item.student_study_group) && (
        <p>
          {item.student_full_name}
          {item.student_full_name && item.student_study_group ? " · " : ""}
          {item.student_study_group}
        </p>
      )}
      {showSubmittedAt ? (
        <p className="muted">
          Подана: {formatSubmittedAt(String(item.created_at))} · {formatCopiesCount(item.copies_count)}
        </p>
      ) : (
        <p className="muted">{formatCopiesCount(item.copies_count)}</p>
      )}
      <p>
        Статус: <strong>{certificateStatusLabel(item.status)}</strong>
      </p>
      {actions}
    </article>
  );
}
