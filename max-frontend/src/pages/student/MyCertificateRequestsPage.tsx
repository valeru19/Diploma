import { useEffect, useState } from "react";

import { fetchMyCertificateRequests, type CertificateRequest } from "@/api/certificates";
import { CertificateRequestCard } from "@/components/CertificateRequestCard";
import { EmptyState } from "@/components/EmptyState";
import { extractApiError } from "@/lib/errors";
import { notifyCertificateRequestsChanged } from "@/lib/certificateRequestEvents";

export function MyCertificateRequestsPage() {
  const [items, setItems] = useState<CertificateRequest[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    void fetchMyCertificateRequests()
      .then((data) => {
        if (cancelled) return;
        setItems(data);
        notifyCertificateRequestsChanged();
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setError(extractApiError(err) ?? "Не удалось загрузить заявки");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  if (loading) {
    return <p className="muted auth-hint">Загрузка заявок…</p>;
  }

  if (error) {
    return <div className="error">{error}</div>;
  }

  if (items.length === 0) {
    return <EmptyState title="Заявок пока нет" hint="Оформите справку в разделе «Заказ»." />;
  }

  return (
    <div className="stack">
      <h2>Мои заявки</h2>
      {items.map((item) => (
        <CertificateRequestCard key={item.primary_key} item={item} showSubmittedAt />
      ))}
    </div>
  );
}
