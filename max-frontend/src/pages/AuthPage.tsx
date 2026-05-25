/**
 * Страница входа (/auth).
 *
 * В MAX: без поля initData — только «Загрузка…», затем авто POST /auth/max/init
 * и форма секретного ключа (если password_required) или вход в приложение.
 *
 * В обычном браузере: ручной initData для отладки.
 */
import { useEffect, useRef, useState, type FormEvent } from "react";
import { useLocation, useNavigate } from "react-router-dom";

import { authInit, authWithPassword } from "@/api/auth";
import { useAuth } from "@/auth/AuthContext";
import {
  clearLogoutManualLoginFlag,
  isLogoutManualLoginRequired,
} from "@/auth/logoutFlag";
import {
  isMaxWebAppClient,
  readInitDataFromMax,
  waitForMaxInitData,
} from "@/auth/maxWebApp";
import { extractApiError } from "@/lib/errors";

type Phase = "init" | "password";
type MaxClientMode = "loading" | "in_max" | "browser";

const AUTO_INIT_COOLDOWN_KEY = "max_auth_auto_init_cooldown_ms";

function isAutoInitOnCooldown(): boolean {
  const raw = sessionStorage.getItem(AUTO_INIT_COOLDOWN_KEY);
  if (!raw) return false;
  const until = Number.parseInt(raw, 10);
  return Number.isFinite(until) && Date.now() < until;
}

function startAutoInitCooldown(ms = 60_000): void {
  sessionStorage.setItem(AUTO_INIT_COOLDOWN_KEY, String(Date.now() + ms));
}

const COOKIE_SESSION_ERROR =
  "Сервер принял вход, но браузер не сохранил cookie сессии. Проверьте HTTPS, AUTH_COOKIE_SECURE и CORS на бэкенде.";

export function AuthPage() {
  const [initData, setInitData] = useState<string>(() => readInitDataFromMax());
  const [phase, setPhase] = useState<Phase>("init");
  const [password, setPassword] = useState<string>("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<boolean>(false);
  /** Сначала всегда loading — не показываем форму initData до проверки SDK. */
  const [maxClientMode, setMaxClientMode] = useState<MaxClientMode>("loading");
  const autoInitAttempted = useRef(false);
  const [loggedOutHint, setLoggedOutHint] = useState(() => isLogoutManualLoginRequired());

  useEffect(() => {
    autoInitAttempted.current = false;
  }, []);

  const { markAuthenticated, isAuthenticated } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from = (location.state as { from?: { pathname: string } } | null)?.from?.pathname ?? "/messages";

  const isInsideMax = maxClientMode === "in_max" || maxClientMode === "loading";

  const finishLogin = async (): Promise<boolean> => {
    const ok = await markAuthenticated();
    if (!ok) {
      setError(COOKIE_SESSION_ERROR);
      startAutoInitCooldown();
    } else {
      clearLogoutManualLoginFlag();
      setLoggedOutHint(false);
    }
    return ok;
  };

  const resolveInitData = (): string => initData.trim() || readInitDataFromMax().trim();

  const runAuthInit = async (raw: string): Promise<void> => {
    const response = await authInit(raw.trim());
    if (response.password_required) {
      setPhase("password");
      setError(null);
    } else if (response.authenticated) {
      await finishLogin();
    }
  };

  const startAuthInit = async (raw: string): Promise<void> => {
    setBusy(true);
    setError(null);
    try {
      await runAuthInit(raw);
    } catch (err: unknown) {
      setError(extractApiError(err) ?? "Ошибка проверки initData");
      startAutoInitCooldown(30_000);
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    if (isAuthenticated) {
      navigate(from, { replace: true });
    }
  }, [isAuthenticated, navigate, from]);

  useEffect(() => {
    let cancelled = false;
    void waitForMaxInitData().then((value) => {
      if (cancelled) return;
      if (value) {
        setInitData(value);
      }
      setMaxClientMode(isMaxWebAppClient() || Boolean(value) ? "in_max" : "browser");
    });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (
      isAuthenticated ||
      phase !== "init" ||
      busy ||
      autoInitAttempted.current ||
      maxClientMode === "loading" ||
      isAutoInitOnCooldown()
    ) {
      return;
    }
    if (maxClientMode === "browser" && isLogoutManualLoginRequired()) {
      return;
    }
    const raw = resolveInitData();
    if (!raw) {
      if (maxClientMode === "in_max") {
        setError("Не удалось получить данные из MAX. Закройте и снова откройте мини-приложение из чата с ботом.");
      }
      return;
    }
    autoInitAttempted.current = true;
    void startAuthInit(raw);
  }, [initData, phase, isAuthenticated, maxClientMode, busy]);

  const submitInitBrowser = async (event: FormEvent) => {
    event.preventDefault();
    clearLogoutManualLoginFlag();
    setLoggedOutHint(false);
    const raw = resolveInitData();
    if (!raw) {
      setError("initData пустой. Откройте mini app внутри MAX или вставьте initData вручную.");
      return;
    }
    setInitData(raw);
    autoInitAttempted.current = true;
    await startAuthInit(raw);
  };

  const submitContinueInMax = async () => {
    clearLogoutManualLoginFlag();
    setLoggedOutHint(false);
    const raw = resolveInitData();
    if (!raw) {
      setError("Не удалось получить данные из MAX. Перезапустите мини-приложение.");
      return;
    }
    autoInitAttempted.current = true;
    await startAuthInit(raw);
  };

  const submitPassword = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    const raw = resolveInitData();
    if (!raw) {
      setError("Сессия MAX недоступна. Перезапустите мини-приложение.");
      return;
    }
    setBusy(true);
    try {
      const response = await authWithPassword(raw, password);
      if (response.authenticated) {
        await finishLogin();
      }
    } catch (err: unknown) {
      setError(extractApiError(err) ?? "Не удалось подтвердить пароль");
    } finally {
      setBusy(false);
    }
  };

  if (phase === "password") {
    return (
      <div className="card card--auth">
        <h2>Секретный ключ</h2>
        <p className="muted auth-hint">Введите ключ доступа деканата для MAX Broadcast.</p>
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
            <button type="submit" className="secondary btn-hover-success" disabled={busy || !password}>
              {busy ? "Проверяем..." : "Войти"}
            </button>
            {!isInsideMax && (
              <button
                type="button"
                className="secondary btn-hover-danger"
                onClick={() => {
                  setPhase("init");
                  setPassword("");
                  setError(null);
                }}
                disabled={busy}
              >
                Назад
              </button>
            )}
          </div>
          {error && <div className="error">{error}</div>}
        </form>
      </div>
    );
  }

  if (isInsideMax) {
    return (
      <div className="card card--auth">
        <h2>Вход в MAX Broadcast</h2>
        {(maxClientMode === "loading" || busy) && !error && (
          <p className="muted auth-hint" role="status">
            {maxClientMode === "loading" ? "Подключение к MAX…" : "Проверка доступа…"}
          </p>
        )}
        {loggedOutHint && !busy && (
          <>
            <p className="muted auth-hint auth-hint--logout">
              Вы вышли из учётной записи. Нажмите «Продолжить», затем введите секретный ключ.
            </p>
            <div className="row row--actions">
              <button
                type="button"
                className="secondary btn-hover-success"
                disabled={busy}
                onClick={() => void submitContinueInMax()}
              >
                {busy ? "Проверяем..." : "Продолжить"}
              </button>
            </div>
          </>
        )}
        {error && <div className="error">{error}</div>}
      </div>
    );
  }

  return (
    <div className="card card--auth">
      <h2>Авторизация в MAX Broadcast</h2>
      <p className="muted auth-hint">
        Отладка в браузере: вставьте initData из MAX или откройте мини-приложение в клиенте MAX.
      </p>
      {loggedOutHint && (
        <p className="muted auth-hint auth-hint--logout">
          Вы вышли из учётной записи. Войдите снова через initData и ключ деканата.
        </p>
      )}
      <form onSubmit={submitInitBrowser}>
        <label htmlFor="auth-init-data">initData</label>
        <textarea
          id="auth-init-data"
          value={initData}
          onChange={(event) => setInitData(event.target.value)}
          placeholder="initData"
        />
        <div className="row row--actions">
          <button type="submit" className="secondary btn-hover-success" disabled={busy}>
            {busy ? "Проверяем..." : "Продолжить"}
          </button>
        </div>
        {error && <div className="error">{error}</div>}
      </form>
    </div>
  );
}
