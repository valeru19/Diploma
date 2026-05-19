/**
 * Персистентность темы UI (localStorage).
 * Не путать с JWT — токен только в HttpOnly cookie.
 */
export type ThemeMode = "light" | "dark";

const STORAGE_KEY = "max-broadcast-theme";

export function getStoredTheme(): ThemeMode {
  if (typeof window === "undefined") return "light";
  const raw = window.localStorage.getItem(STORAGE_KEY);
  return raw === "dark" ? "dark" : "light";
}

export function persistTheme(mode: ThemeMode): void {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(STORAGE_KEY, mode);
}

export function applyThemeToDocument(mode: ThemeMode): void {
  if (typeof document === "undefined") return;
  document.documentElement.dataset.theme = mode;
  document.documentElement.style.colorScheme = mode === "dark" ? "dark" : "light";
}

/** Вызвать до первого paint (из main.tsx), чтобы не было вспышки светлой темы. */
export function initThemeFromStorage(): void {
  applyThemeToDocument(getStoredTheme());
}
