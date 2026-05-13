import { useState } from "react";
import { Link } from "react-router-dom";

import { BroadcastResultDTO, triggerStartupBroadcast } from "@/api/broadcast";
import { extractApiError } from "@/lib/errors";

export function BroadcastsPage() {
  const [result, setResult] = useState<BroadcastResultDTO | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const runStartup = async () => {
    setError(null);
    setBusy(true);
    try {
      const data = await triggerStartupBroadcast();
      setResult(data);
    } catch (err: unknown) {
      setError(extractApiError(err) ?? "Не удалось запустить рассылку");
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <div className="card">
        <h2>Стартовая рассылка</h2>
        <p className="muted">
          Ручной запуск сценария «обход чатов из MAX API и отправка текста». Результат — сколько отправок успешно и сколько с ошибкой.
        </p>
        <div className="row row--actions">
          <button type="button" disabled={busy} onClick={() => void runStartup()}>
            {busy ? "Выполняется..." : "Запустить стартовую рассылку"}
          </button>
        </div>
        {result && (
          <p className="form--spaced">
            Готово: <strong>успешно {result.sent}</strong>, с ошибкой <strong>{result.failed}</strong>.
          </p>
        )}
        {error && <div className="error">{error}</div>}
      </div>

      <div className="card">
        <h2>Очередь отложенных доставок</h2>
        <p className="muted">
          Постановка по сообщениям и внешним <code>max_chat_id</code>, статусы worker и отмена — в разделе доставок.
        </p>
        <Link to="/deliveries">Перейти к доставкам →</Link>
      </div>
    </>
  );
}
