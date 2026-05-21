/**
 * Страница входа (/auth).
 *
 * Фазы:
 * - init: проверка initData (авто при открытии в MAX или кнопка «Продолжить»).
 * - password: если бэкенд вернул password_required (первый вход сотрудника).
 *
 * После успеха — markAuthenticated() → GET /me; при ошибке cookie — COOKIE_SESSION_ERROR.
 * autoInit: один раз при наличии initData; cooldown в sessionStorage против спама API.
 */
import { useEffect, useRef, useState, type FormEvent } from "react";
import { useLocation, useNavigate } from "react-router-dom";

import { authInit, authWithPassword } from "@/api/auth";
import { useAuth } from "@/auth/AuthContext";
import {
  clearLogoutManualLoginFlag,
  isLogoutManualLoginRequired,
} from "@/auth/logoutFlag";
import { getMaxWebAppInfo, readInitDataFromMax, waitForMaxInitData } from "@/auth/maxWebApp";
import { extractApiError } from "@/lib/errors";

type Phase = "init" | "password";

/** Ключ sessionStorage: не дергать authInit чаще раза в минуту после сбоя. */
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
  "Сервер принял вход, но браузер не сохранил cookie сессии. Перезапустите фронт (npm run dev), проверьте ngrok→5173 и в .env бэкенда: AUTH_COOKIE_PATH=/api.";

export function AuthPage() {
  const [initData, setInitData] = useState<string>(() => readInitDataFromMax());
  const [phase, setPhase] = useState<Phase>("init");
  const [password, setPassword] = useState<string>("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<boolean>(false);
  const [sdkInfo, setSdkInfo] = useState(() => getMaxWebAppInfo());
  const autoInitAttempted = useRef(false);
  const [loggedOutHint, setLoggedOutHint] = useState(() => isLogoutManualLoginRequired());

  const { markAuthenticated, isAuthenticated } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from = (location.state as { from?: { pathname: string } } | null)?.from?.pathname ?? "/messages";

  /** Сервер уже выставил cookie; подтверждаем сессию через /me. */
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
    if (
      isAuthenticated ||
      phase !== "init" ||
      busy ||
      autoInitAttempted.current ||
      isAutoInitOnCooldown() ||
      isLogoutManualLoginRequired()
    ) {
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
      .then(async (response) => {
        if (response.password_required) {
          setPhase("password");
        } else if (response.authenticated) {
          await finishLogin();
        }
      })
      .catch((err: unknown) => {
        setError(extractApiError(err) ?? "Ошибка проверки initData");
        startAutoInitCooldown(30_000);
      })
      .finally(() => {
        setBusy(false);
      });
  }, [initData, phase, isAuthenticated, sdkInfo.available, busy, markAuthenticated]);

  const submitInit = async (event: FormEvent) => {
    event.preventDefault();
    clearLogoutManualLoginFlag();
    setLoggedOutHint(false);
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
      } else if (response.authenticated) {
        await finishLogin();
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
      const response = await authWithPassword(initData.trim(), password);
      if (response.authenticated) {
        await finishLogin();
      }
    } catch (err: unknown) {
      setError(extractApiError(err) ?? "Не удалось подтвердить пароль");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="card card--auth">
      <h2>Авторизация в MAX Broadcast</h2>
      <p className="muted auth-hint">
        Сессия хранится в защищённой HttpOnly cookie. Токен не сохраняется в localStorage.
      </p>
      {loggedOutHint && (
        <p className="muted auth-hint auth-hint--logout">
          Вы вышли из учётной записи. Нажмите «Продолжить» — затем потребуется ввести секретный ключ деканата.
        </p>
      )}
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
            <button type="submit" className="secondary btn-hover-success" disabled={busy}>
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
            <button type="submit" className="secondary btn-hover-success" disabled={busy || !password}>
              {busy ? "Проверяем..." : "Подтвердить"}
            </button>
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
          </div>
          {error && <div className="error">{error}</div>}
        </form>
      )}
    </div>
  );
}
