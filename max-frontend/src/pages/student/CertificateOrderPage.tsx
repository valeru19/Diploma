import { useEffect, useState, type FormEvent } from "react";

import {
  createCertificateRequest,
  fetchCertificateTypes,
  type CertificateType,
} from "@/api/certificates";
import { extractApiError } from "@/lib/errors";
import { certificateStatusLabel } from "@/lib/certificateLabels";
import { notifyCertificateRequestsChanged } from "@/lib/certificateRequestEvents";

const MAX_COPIES = 4;

export function CertificateOrderPage() {
  const [types, setTypes] = useState<CertificateType[]>([]);
  const [selectedTypeId, setSelectedTypeId] = useState<number | null>(null);
  const [variantCode, setVariantCode] = useState<string>("");
  const [copiesCount, setCopiesCount] = useState(1);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const selectedType = types.find((item) => item.primary_key === selectedTypeId) ?? null;

  useEffect(() => {
    void fetchCertificateTypes()
      .then(setTypes)
      .catch((err: unknown) => setError(extractApiError(err) ?? "Не удалось загрузить каталог"));
  }, []);

  useEffect(() => {
    setVariantCode("");
  }, [selectedTypeId]);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (!selectedTypeId) return;
    setBusy(true);
    setError(null);
    setSuccess(null);
    try {
      const created = await createCertificateRequest({
        certificate_type_id: selectedTypeId,
        variant_code: variantCode || null,
        copies_count: copiesCount,
      });
      setSuccess(`Заявка создана. Статус: ${certificateStatusLabel(created.status)}`);
      notifyCertificateRequestsChanged();
    } catch (err: unknown) {
      setError(extractApiError(err) ?? "Не удалось создать заявку");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="card">
      <h2>Заказ справки</h2>
      <form onSubmit={submit}>
        <label htmlFor="cert-type">Вид справки</label>
        <select
          id="cert-type"
          value={selectedTypeId ?? ""}
          onChange={(event) => setSelectedTypeId(Number(event.target.value) || null)}
          required
        >
          <option value="" disabled hidden>
            Выберите вид
          </option>
          {types.map((item) => (
            <option key={item.primary_key} value={item.primary_key}>
              {item.short_title}
            </option>
          ))}
        </select>
        {selectedType?.description && <p className="muted auth-hint">{selectedType.description}</p>}

        {selectedType?.requires_variant && (
          <>
            <label htmlFor="cert-variant">Вариант оформления</label>
            <select
              id="cert-variant"
              value={variantCode}
              onChange={(event) => setVariantCode(event.target.value)}
              required
            >
              <option value="" disabled hidden>
                Выберите вариант
              </option>
              {selectedType.variants.map((variant) => (
                <option key={variant.variant_code} value={variant.variant_code}>
                  {variant.title}
                </option>
              ))}
            </select>
          </>
        )}

        <label htmlFor="cert-copies">Число экземпляров (не более {MAX_COPIES})</label>
        <input
          id="cert-copies"
          type="number"
          min={1}
          max={MAX_COPIES}
          value={copiesCount}
          onChange={(event) => {
            const next = Number(event.target.value);
            if (Number.isNaN(next)) return;
            setCopiesCount(Math.min(MAX_COPIES, Math.max(1, next)));
          }}
        />

        <div className="row row--actions">
          <button type="submit" className="secondary btn-hover-success" disabled={busy || !selectedTypeId}>
            {busy ? "Отправляем…" : "Отправить заявку"}
          </button>
        </div>
      </form>
      {error && <div className="error">{error}</div>}
      {success && <div className="success">{success}</div>}
    </div>
  );
}
