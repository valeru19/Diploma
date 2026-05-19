/**
 * Плейсхолдеры загрузки (shimmer), пока ждём ответ API.
 * Используются на MessagesPage, ChatsPage, DeliveriesPage вместо пустой таблицы.
 */
type SkeletonLineWidth = "full" | "chat-title" | "chat-sub" | "table-a" | "table-b" | "table-c";

const WIDTH_CLASS: Record<SkeletonLineWidth, string> = {
  full: "skeleton-line--full",
  "chat-title": "skeleton-line--chat-title",
  "chat-sub": "skeleton-line--chat-sub",
  "table-a": "skeleton-line--table-a",
  "table-b": "skeleton-line--table-b",
  "table-c": "skeleton-line--table-c",
};

export function SkeletonLine({ width = "full" }: { width?: SkeletonLineWidth }) {
  const w = WIDTH_CLASS[width] ?? WIDTH_CLASS.full;
  return <span className={`skeleton skeleton--line ${w}`.trim()} />;
}

export function SkeletonBlock({ className = "" }: { className?: string }) {
  const cls = `skeleton skeleton--block ${className}`.trim();
  return <div className={cls} />;
}

export function ChatsGridSkeleton({ count = 5 }: { count?: number }) {
  return (
    <div className="chat-card-grid" aria-busy="true" aria-label="Загрузка">
      {Array.from({ length: count }).map((_, i) => (
        <div key={i} className="chat-card chat-card--skeleton">
          <SkeletonLine width="chat-title" />
          <SkeletonLine width="chat-sub" />
          <div className="chat-card__skeleton-actions">
            <SkeletonBlock className="skeleton--btn" />
            <SkeletonBlock className="skeleton--btn" />
          </div>
        </div>
      ))}
    </div>
  );
}

export function TableRowsSkeleton({ rows = 5 }: { rows?: number }) {
  return (
    <div className="table-skeleton" aria-busy="true" aria-label="Загрузка">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="table-skeleton__row">
          <SkeletonLine width="table-a" />
          <SkeletonLine width="table-b" />
          <SkeletonLine width="table-c" />
        </div>
      ))}
    </div>
  );
}

export function FieldsetChatsSkeleton() {
  return (
    <div className="fieldset-skeleton" aria-busy="true" aria-label="Загрузка">
      {Array.from({ length: 4 }).map((_, i) => (
        <SkeletonBlock key={i} className="skeleton--chat-row" />
      ))}
    </div>
  );
}
