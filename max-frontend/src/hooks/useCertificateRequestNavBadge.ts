/**
 * Счётчики заявок на справки для бейджа в навигации.
 * Деканат: status=accepted (новые). Студент: status=ready (готовы к выдаче).
 * Обновление: опрос, возврат на вкладку, notifyCertificateRequestsChanged().
 */
import { useCallback, useEffect, useState } from "react";

import { fetchDeanCertificateRequests, fetchMyCertificateRequests } from "@/api/certificates";
import { CERTIFICATE_REQUESTS_CHANGED_EVENT } from "@/lib/certificateRequestEvents";

const POLL_MS = 30_000;

function usePollingCount(
  enabled: boolean,
  refreshKey: string,
  fetchCount: () => Promise<number>,
): number {
  const [count, setCount] = useState(0);

  const refresh = useCallback(async () => {
    if (!enabled) {
      setCount(0);
      return;
    }
    try {
      setCount(await fetchCount());
    } catch {
      /* не ломаем шапку при временной ошибке API */
    }
  }, [enabled, fetchCount]);

  useEffect(() => {
    void refresh();
    if (!enabled) return;

    const pollId = window.setInterval(() => void refresh(), POLL_MS);
    const onVisible = () => {
      if (document.visibilityState === "visible") void refresh();
    };
    const onChanged = () => void refresh();

    document.addEventListener("visibilitychange", onVisible);
    window.addEventListener(CERTIFICATE_REQUESTS_CHANGED_EVENT, onChanged);

    return () => {
      window.clearInterval(pollId);
      document.removeEventListener("visibilitychange", onVisible);
      window.removeEventListener(CERTIFICATE_REQUESTS_CHANGED_EVENT, onChanged);
    };
  }, [enabled, refresh, refreshKey]);

  return count;
}

/** Количество заявок «Принята» для пункта «Заявки на справки» (деканат). */
export function useAcceptedCertificateRequestCount(enabled: boolean, refreshKey = ""): number {
  const fetchCount = useCallback(async () => {
    const { total } = await fetchDeanCertificateRequests({ status: "accepted", limit: 1 });
    return total;
  }, []);

  return usePollingCount(enabled, refreshKey, fetchCount);
}

/** Количество заявок «Готова к выдаче» для пункта «Мои заявки» (студент). */
export function useReadyCertificateRequestCount(enabled: boolean, refreshKey = ""): number {
  const fetchCount = useCallback(async () => {
    const items = await fetchMyCertificateRequests({ status: "ready" });
    return items.length;
  }, []);

  return usePollingCount(enabled, refreshKey, fetchCount);
}
