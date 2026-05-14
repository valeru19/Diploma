import { useEffect, useRef, useState, type FormEvent } from "react";
import { useLocation, useNavigate } from "react-router-dom";

import { authInit, authWithPassword } from "@/api/auth";
import { useAuth } from "@/auth/AuthContext";
import { getMaxWebAppInfo, readInitDataFromMax, waitForMaxInitData } from "@/auth/maxWebApp";
import { extractApiError } from "@/lib/errors";

type Phase = "init" | "password";

export function AuthPage() {
  const [initData, setInitData] = useState<string>(() => readInitDataFromMax());
  const [phase, setPhase] = useState<Phase>("init");
  const [password, setPassword] = useState<string>("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<boolean>(false);
  const [sdkInfo, setSdkInfo] = useState(() => getMaxWebAppInfo());
  const autoInitAttempted = useRef(false);

  const { login, isAuthenticated } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from = (location.state as { from?: { pathname: string } } | null)?.from?.pathname ?? "/messages";

  useEffect(() => {
    if (isAuthenticated) {
      navigate(from, { replace: true });
    }
  }, [isAuthenticated, navigate, from]);

  useEffect(() => {
    let cancelled = false;
    void waitForMaxInitData().then((value) => {
      if (cancelled) return;
      setSdkInfo(getMaxWebAppInfo());
      if (value) {
        setInitData((current) => (current ? current : value));
      }
    });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (isAuthenticated || phase !== "init" || busy || autoInitAttempted.current) {
      return;
    }
    const raw = initData.trim();
    if (!raw || !sdkInfo.available) {
      return;
    }
    autoInitAttempted.current = true;
    setBusy(true);
    setError(null);
    void authInit(raw)
      .then((response) => {
        if (response.password_required) {
          setPhase("password");
        } else if (response.token) {
          login(response.token.access_token);
        }
      })
      .catch((err: unknown) => {
        setError(extractApiError(err) ?? "Ошибка проверки initData");
      })
      .finally(() => {
        setBusy(false);
      });
  }, [initData, phase, isAuthenticated, sdkInfo.available, busy, login]);

  const submitInit = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    if (!initData.trim()) {
      setError("initData пустой. Откройте mini app внутри MAX или вставьте initData вручную.");
      return;
    }
    setBusy(true);
    try {
      const response = await authInit(initData.trim());
      if (response.password_required) {
        setPhase("password");
      } else if (response.token) {
        login(response.token.access_token);
      }
    } catch (err: unknown) {
      setError(extractApiError(err) ?? "Ошибка проверки initData");
    } finally {
      setBusy(false);
    }
  };

  const submitPassword = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const token = await authWithPassword(initData.trim(), password);
      login(token.access_token);
    } catch (err: unknown) {
      setError(extractApiError(err) ?? "Не удалось подтвердить пароль");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="card card--auth">
      <h2>Авторизация в MAX Broadcast</h2>
      {phase === "init" && (
        <form onSubmit={submitInit}>
          <label htmlFor="auth-init-data">initData</label>
          <textarea
            id="auth-init-data"
            value={initData}
            onChange={(event) => setInitData(event.target.value)}
            placeholder="initData"
          />
          <div className="row row--actions">
            <button type="submit" disabled={busy}>
              {busy ? "Проверяем..." : "Продолжить"}
            </button>
            <button
              type="button"
              className="secondary"
              onClick={() => {
                setSdkInfo(getMaxWebAppInfo());
                setInitData(readInitDataFromMax());
              }}
              disabled={busy}
            >
              Перечитать из WebApp
            </button>
          </div>
          {error && <div className="error">{error}</div>}
        </form>
      )}
      {phase === "password" && (
        <form onSubmit={submitPassword}>
          <label htmlFor="auth-password">Секретный ключ</label>
          <input
            id="auth-password"
            type="password"
            placeholder="ключ доступа"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            autoFocus
          />
          <div className="row row--actions">
            <button type="submit" disabled={busy || !password}>
              {busy ? "Проверяем..." : "Подтвердить"}
            </button>
            <button
              type="button"
              className="secondary"
              onClick={() => {
                setPhase("init");
                setPassword("");
                setError(null);
              }}
              disabled={busy}
            >
              Назад
            </button>
          </div>
          {error && <div className="error">{error}</div>}
        </form>
      )}
    </div>
  );
}
