import { useEffect, useState } from "react";

import {
  fetchDeanCertificateRequests,
  updateCertificateRequestStatus,
  type CertificateRequest,
} from "@/api/certificates";
import { CertificateRequestCard } from "@/components/CertificateRequestCard";
import { EmptyState } from "@/components/EmptyState";
import { extractApiError } from "@/lib/errors";
import {
  CERTIFICATE_STATUS_LABEL,
  certificateDeanNextStatus,
} from "@/lib/certificateLabels";
import { notifyCertificateRequestsChanged } from "@/lib/certificateRequestEvents";

export function CertificateRequestsPage() {
  const [items, setItems] = useState<CertificateRequest[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<number | null>(null);

  const reload = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchDeanCertificateRequests({ limit: 100 });
      setItems(data.items);
      notifyCertificateRequestsChanged();
    } catch (err: unknown) {
      setError(extractApiError(err) ?? "Не удалось загрузить реестр");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void reload();
  }, []);

  const advanceStatus = async (item: CertificateRequest) => {
    const next = certificateDeanNextStatus(item.status);
    if (!next) return;
    setBusyId(item.primary_key);
    setError(null);
    try {
      const updated = await updateCertificateRequestStatus(item.primary_key, next);
      setItems((prev) =>
        prev.map((row) => (row.primary_key === updated.primary_key ? updated : row)),
      );
      notifyCertificateRequestsChanged();
    } catch (err: unknown) {
      setError(extractApiError(err) ?? "Не удалось обновить статус");
    } finally {
      setBusyId(null);
    }
  };

  if (loading) {
    return <p className="muted auth-hint">Загрузка заявок…</p>;
  }

  return (
    <div className="stack">
      <h2>Заявки на справки</h2>
      {error && <div className="error">{error}</div>}
      {items.length === 0 ? (
        <EmptyState title="Новых заявок нет" />
      ) : (
        items.map((item) => {
          const nextStatus = certificateDeanNextStatus(item.status);
          return (
            <CertificateRequestCard
              key={item.primary_key}
              item={item}
              actions={
                nextStatus ? (
                  <button
                    type="button"
                    className="secondary btn-hover-success"
                    disabled={busyId === item.primary_key}
                    onClick={() => void advanceStatus(item)}
                  >
                    {busyId === item.primary_key
                      ? "Сохраняем…"
                      : `Перевести в «${CERTIFICATE_STATUS_LABEL[nextStatus]}»`}
                  </button>
                ) : undefined
              }
            />
          );
        })
      )}
    </div>
  );
}
