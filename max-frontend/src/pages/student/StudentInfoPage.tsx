import { useEffect, useState } from "react";

import { fetchStudentInfoBlocks, type StudentInfoBlock } from "@/api/student";
import { EmptyState } from "@/components/EmptyState";
import { extractApiError } from "@/lib/errors";

export function StudentInfoPage() {
  const [blocks, setBlocks] = useState<StudentInfoBlock[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    void fetchStudentInfoBlocks()
      .then(setBlocks)
      .catch((err: unknown) => setError(extractApiError(err) ?? "Не удалось загрузить справку"))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return <p className="muted auth-hint">Загрузка…</p>;
  }

  if (error) {
    return <div className="error">{error}</div>;
  }

  if (blocks.length === 0) {
    return <EmptyState title="Справочная информация пока не опубликована" />;
  }

  return (
    <div className="stack">
      <h2>Справочная информация</h2>
      {blocks.map((block) => (
        <article key={block.block_key} className="card">
          <h3>{block.title}</h3>
          <div
            className="student-info-html"
            dangerouslySetInnerHTML={{ __html: block.content_html }}
          />
        </article>
      ))}
    </div>
  );
}
