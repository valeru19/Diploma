/**
 * Страница входа (/auth): выбор контура (деканат / студент) и соответствующая форма.
 */
import { useEffect, useRef, useState, type FormEvent } from "react";
import { useLocation, useNavigate } from "react-router-dom";

import { authInit, authWithPassword } from "@/api/auth";
import { authStudent } from "@/api/studentAuth";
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
import { homePathForRole } from "@/auth/roleTypes";
import { extractApiError } from "@/lib/errors";

type AuthContour = "dean" | "student" | null;
type Phase = "role" | "dean_flow" | "password" | "student_form";
type MaxClientMode = "loading" | "in_max" | "browser";

const COOKIE_SESSION_ERROR =
  "Сервер принял вход, но браузер не сохранил cookie сессии. Проверьте HTTPS, AUTH_COOKIE_SECURE и CORS на бэкенде.";

export function AuthPage() {
  const [contour, setContour] = useState<AuthContour>(null);
  const [phase, setPhase] = useState<Phase>("role");
  const [initData, setInitData] = useState<string>(() => readInitDataFromMax());
  const [password, setPassword] = useState("");
  const [externalStudentId, setExternalStudentId] = useState("");
  const [fullName, setFullName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [maxClientMode, setMaxClientMode] = useState<MaxClientMode>("loading");
  const deanInitAttempted = useRef(false);
  const [loggedOutHint, setLoggedOutHint] = useState(() => isLogoutManualLoginRequired());

  const { markAuthenticated, isAuthenticated, session } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from =
    (location.state as { from?: { pathname: string } } | null)?.from?.pathname ??
    homePathForRole(session?.role);

  const isInsideMax = maxClientMode === "in_max" || maxClientMode === "loading";
  const resolveInitData = (): string => initData.trim() || readInitDataFromMax().trim();

  const finishLogin = async (targetPath?: string): Promise<boolean> => {
    const ok = await markAuthenticated();
    if (!ok) {
      setError(COOKIE_SESSION_ERROR);
      return false;
    }
    clearLogoutManualLoginFlag();
    setLoggedOutHint(false);
    navigate(targetPath ?? homePathForRole(session?.role), { replace: true });
    return true;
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
      if (value) setInitData(value);
      setMaxClientMode(isMaxWebAppClient() || Boolean(value) ? "in_max" : "browser");
    });
    return () => {
      cancelled = true;
    };
  }, []);

  const startDeanInit = async (raw: string) => {
    setBusy(true);
    setError(null);
    try {
      const response = await authInit(raw.trim());
      if (response.password_required) {
        setPhase("password");
      } else if (response.authenticated) {
        await finishLogin("/messages");
      }
    } catch (err: unknown) {
      setError(extractApiError(err) ?? "Ошибка проверки initData");
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    if (phase !== "dean_flow" || contour !== "dean" || deanInitAttempted.current || busy) {
      return;
    }
    const raw = resolveInitData();
    if (!raw) {
      if (maxClientMode === "in_max") {
        setError("Не удалось получить данные из MAX. Перезапустите мини-приложение.");
      }
      return;
    }
    deanInitAttempted.current = true;
    void startDeanInit(raw);
  }, [phase, contour, maxClientMode, busy]);

  const selectContour = (next: AuthContour) => {
    setContour(next);
    setError(null);
    deanInitAttempted.current = false;
    if (next === "dean") {
      setPhase("dean_flow");
    } else {
      setPhase("student_form");
    }
  };

  const submitPassword = async (event: FormEvent) => {
    event.preventDefault();
    const raw = resolveInitData();
    if (!raw) {
      setError("Сессия MAX недоступна. Перезапустите мини-приложение.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const response = await authWithPassword(raw, password);
      if (response.authenticated) {
        await finishLogin("/messages");
      }
    } catch (err: unknown) {
      setError(extractApiError(err) ?? "Не удалось подтвердить пароль");
    } finally {
      setBusy(false);
    }
  };

  const submitStudent = async (event: FormEvent) => {
    event.preventDefault();
    const raw = resolveInitData();
    if (!raw) {
      setError("Сессия MAX недоступна. Перезапустите мини-приложение.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await authStudent(raw, externalStudentId.trim(), fullName.trim());
      await finishLogin("/student");
    } catch (err: unknown) {
      setError(extractApiError(err) ?? "Не удалось подтвердить данные обучающегося");
    } finally {
      setBusy(false);
    }
  };

  if (phase === "role") {
    return (
      <div className="card card--auth">
        <h2>Вход в MAX Broadcast</h2>
        <p className="muted auth-hint">Выберите, как вы используете мини-приложение.</p>
        <div className="row row--actions auth-role-actions">
          <button type="button" className="secondary btn-hover-success" onClick={() => selectContour("dean")}>
            Сотрудник деканата
          </button>
          <button type="button" className="secondary" onClick={() => selectContour("student")}>
            Студент
          </button>
        </div>
        {loggedOutHint && (
          <p className="muted auth-hint auth-hint--logout">Вы вышли из учётной записи. Выберите контур снова.</p>
        )}
      </div>
    );
  }

  if (phase === "password") {
    return (
      <div className="card card--auth">
        <h2>Секретный ключ</h2>
        <p className="muted auth-hint">Введите ключ доступа деканата.</p>
        <form onSubmit={submitPassword}>
          <label htmlFor="auth-password">Секретный ключ</label>
          <input
            id="auth-password"
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            autoFocus
          />
          <div className="row row--actions">
            <button type="submit" className="secondary btn-hover-success" disabled={busy || !password}>
              {busy ? "Проверяем…" : "Войти"}
            </button>
            <button type="button" className="secondary" onClick={() => setPhase("role")} disabled={busy}>
              Назад
            </button>
          </div>
          {error && <div className="error">{error}</div>}
        </form>
      </div>
    );
  }

  if (phase === "student_form") {
    return (
      <div className="card card--auth">
        <h2>Вход студента</h2>
        <p className="muted auth-hint">Укажите данные как в зачётной книжке.</p>
        {!isInsideMax && (
          <>
            <label htmlFor="auth-init-data">initData (отладка)</label>
            <textarea
              id="auth-init-data"
              value={initData}
              onChange={(event) => setInitData(event.target.value)}
              placeholder="initData"
            />
          </>
        )}
        <form onSubmit={submitStudent}>
          <label htmlFor="student-id">Номер зачётной книжки</label>
          <input
            id="student-id"
            value={externalStudentId}
            onChange={(event) => setExternalStudentId(event.target.value)}
            required
          />
          <label htmlFor="student-name">ФИО</label>
          <input
            id="student-name"
            value={fullName}
            onChange={(event) => setFullName(event.target.value)}
            required
          />
          <div className="row row--actions">
            <button
              type="submit"
              className="secondary btn-hover-success"
              disabled={busy || !externalStudentId.trim() || !fullName.trim()}
            >
              {busy ? "Проверяем…" : "Войти"}
            </button>
            <button type="button" className="secondary" onClick={() => setPhase("role")} disabled={busy}>
              Назад
            </button>
          </div>
          {error && <div className="error">{error}</div>}
        </form>
      </div>
    );
  }

  return (
    <div className="card card--auth">
      <h2>Вход сотрудника</h2>
      {(maxClientMode === "loading" || busy) && !error && (
        <p className="muted auth-hint" role="status">
          {maxClientMode === "loading" ? "Подключение к MAX…" : "Проверка доступа…"}
        </p>
      )}
      {!isInsideMax && (
        <form
          onSubmit={(event) => {
            event.preventDefault();
            void startDeanInit(resolveInitData());
          }}
        >
          <label htmlFor="auth-init-data-dean">initData</label>
          <textarea
            id="auth-init-data-dean"
            value={initData}
            onChange={(event) => setInitData(event.target.value)}
          />
          <button type="submit" className="secondary btn-hover-success" disabled={busy}>
            Продолжить
          </button>
        </form>
      )}
      <div className="row row--actions">
        <button type="button" className="secondary" onClick={() => setPhase("role")} disabled={busy}>
          Назад
        </button>
      </div>
      {error && <div className="error">{error}</div>}
    </div>
  );
}
