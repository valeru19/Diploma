/** Пустой список: заголовок + подсказка (без данных после успешной загрузки). */
import type { ReactNode } from "react";

type EmptyStateProps = {
  title: string;
  hint?: string;
  children?: ReactNode;
};

export function EmptyEnvelopeIcon() {
  return (
    <svg className="empty-state__icon" viewBox="0 0 80 80" width="80" height="80" aria-hidden>
      <defs>
        <linearGradient id="emptyEnvGrad" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#3B82F6" stopOpacity="0.35" />
          <stop offset="100%" stopColor="#A78BFA" stopOpacity="0.25" />
        </linearGradient>
      </defs>
      <rect x="12" y="22" width="56" height="40" rx="6" fill="none" stroke="url(#emptyEnvGrad)" strokeWidth="2" />
      <path d="M12 28 40 48 68 28" fill="none" stroke="url(#emptyEnvGrad)" strokeWidth="2" strokeLinecap="round" />
      <circle cx="40" cy="38" r="4" fill="url(#emptyEnvGrad)" opacity="0.5" />
    </svg>
  );
}

export function EmptyState({ title, hint, children }: EmptyStateProps) {
  return (
    <div className="empty-state">
      {children ?? <EmptyEnvelopeIcon />}
      <p className="empty-state__title">{title}</p>
      {hint ? <p className="empty-state__hint">{hint}</p> : null}
    </div>
  );
}
