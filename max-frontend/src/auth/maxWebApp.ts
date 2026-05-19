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

export function readInitDataFromMax(): string {
  if (typeof window === "undefined") return "";
  return window.WebApp?.initData ?? "";
}

export function getMaxWebAppInfo(): MaxWebAppInfo {
  if (typeof window === "undefined" || !window.WebApp) {
    return { available: false, initData: "" };
  }
  return {
    available: true,
    initData: window.WebApp.initData ?? "",
    platform: window.WebApp.platform,
    version: window.WebApp.version,
  };
}

/**
 * Дожидается появления непустого window.WebApp.initData либо тайм-аута.
 * Нужно потому, что max-web-app.js подключён обычным <script> и React
 * может смонтироваться раньше, чем SDK успеет заполнить window.WebApp.
 */
export async function waitForMaxInitData(timeoutMs = 2000): Promise<string> {
  if (typeof window === "undefined") return "";
  const existing = window.WebApp?.initData;
  if (existing) {
    window.WebApp?.ready?.();
    return existing;
  }

  return new Promise<string>((resolve) => {
    const startedAt = Date.now();
    const intervalId = window.setInterval(() => {
      const value = window.WebApp?.initData;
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
