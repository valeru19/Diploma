/**
 * Интеграция с MAX Mini App SDK (скрипт max-web-app.js в index.html).
 *
 * initData — подписанная строка пользователя; бэкенд проверяет HMAC в POST /auth/max/init.
 * waitForMaxInitData — polling, т.к. React монтируется раньше, чем SDK заполнит window.WebApp.
 */
declare global {
  interface Window {
    WebApp?: {
      initData?: string;
      initDataUnsafe?: Record<string, unknown>;
      platform?: string;
      version?: string;
      ready?: () => void;
      onEvent?: (name: string, handler: (...args: unknown[]) => void) => void;
    };
  }
}

export interface MaxWebAppInfo {
  available: boolean;
  initData: string;
  platform?: string;
  version?: string;
}

function readInitDataFromUrlSearch(): string {
  if (typeof window === "undefined") return "";
  const params = new URLSearchParams(window.location.search);
  return params.get("WebAppData") ?? params.get("tgWebAppData") ?? "";
}

/** initData из URL (#WebAppData=… или ?WebAppData=…). */
export function readInitDataFromUrlHash(): string {
  if (typeof window === "undefined") return "";
  const raw = window.location.hash?.replace(/^#/, "").trim();
  if (!raw) return "";
  const params = new URLSearchParams(raw.startsWith("?") ? raw.slice(1) : raw);
  return params.get("WebAppData") ?? params.get("tgWebAppData") ?? "";
}

export function readInitDataFromMax(): string {
  if (typeof window === "undefined") return "";
  const fromSdk = window.WebApp?.initData?.trim() ?? "";
  if (fromSdk) return fromSdk;
  const fromHash = readInitDataFromUrlHash().trim();
  if (fromHash) return fromHash;
  return readInitDataFromUrlSearch().trim();
}

export function getMaxWebAppInfo(): MaxWebAppInfo {
  if (typeof window === "undefined") {
    return { available: false, initData: "" };
  }
  const initData = readInitDataFromMax();
  if (!window.WebApp) {
    return { available: false, initData };
  }
  return {
    available: true,
    initData,
    platform: window.WebApp.platform,
    version: window.WebApp.version,
  };
}

/** Мини-приложение открыто в клиенте MAX (не обычный браузер без SDK). */
export function isMaxWebAppClient(): boolean {
  if (typeof window === "undefined") return false;
  if (window.WebApp) return true;
  return Boolean(readInitDataFromMax());
}

/**
 * Дожидается появления непустого initData либо тайм-аута.
 * Внутри MAX WebView SDK иногда заполняет initData позже первого render React.
 */
export async function waitForMaxInitData(timeoutMs = 10_000): Promise<string> {
  if (typeof window === "undefined") return "";

  const pick = (): string => readInitDataFromMax();
  const existing = pick();
  if (existing) {
    window.WebApp?.ready?.();
    return existing;
  }

  return new Promise<string>((resolve) => {
    const startedAt = Date.now();
    const intervalId = window.setInterval(() => {
      const value = pick();
      if (value) {
        window.WebApp?.ready?.();
        window.clearInterval(intervalId);
        resolve(value);
        return;
      }
      if (Date.now() - startedAt >= timeoutMs) {
        window.clearInterval(intervalId);
        resolve("");
      }
    }, 100);
  });
}

export {};
