/** Кнопка в шапке: переключение light/dark через ThemeContext. */
import { useTheme } from "@/theme/ThemeContext";

function IconSun() {
  return (
    <svg viewBox="0 0 24 24" width="15" height="15" aria-hidden className="theme-toggle__svg">
      <path
        fill="currentColor"
        fillRule="evenodd"
        d="M12 2.25a.75.75 0 0 1 .75.75v2.25a.75.75 0 0 1-1.5 0V3a.75.75 0 0 1 .75-.75ZM7.5 12a4.5 4.5 0 1 1 9 0 4.5 4.5 0 0 1-9 0ZM18.894 6.166a.75.75 0 0 0-1.06-1.06l-1.591 1.59a.75.75 0 1 0 1.06 1.061l1.591-1.59ZM21.75 12a.75.75 0 0 1-.75.75h-2.25a.75.75 0 0 1 0-1.5H21a.75.75 0 0 1 .75.75ZM17.834 18.894a.75.75 0 0 0 1.06-1.06l-1.59-1.591a.75.75 0 1 0-1.061 1.06l1.59 1.591ZM12 18a.75.75 0 0 1 .75.75V21a.75.75 0 0 1-1.5 0v-2.25A.75.75 0 0 1 12 18ZM7.758 17.303a.75.75 0 0 0-1.061-1.06l-1.591 1.59a.75.75 0 0 0 1.06 1.061l1.591-1.59ZM6 12a.75.75 0 0 1-.75.75H3a.75.75 0 0 1 0-1.5h2.25A.75.75 0 0 1 6 12ZM6.697 7.757a.75.75 0 0 0 1.06-1.06l-1.59-1.591a.75.75 0 0 0-1.061 1.06l1.59 1.591ZM12 6a.75.75 0 0 1 .75-.75V3a.75.75 0 0 1 1.5 0v2.25A.75.75 0 0 1 12 6Z"
        clipRule="evenodd"
      />
    </svg>
  );
}

/** Полумесяц: контур «C», без заливки диска. */
function IconMoon() {
  return (
    <svg
      viewBox="0 0 24 24"
      width="15"
      height="15"
      aria-hidden
      className="theme-toggle__svg theme-toggle__svg--stroke"
      fill="none"
    >
      <path
        d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export function ThemeToggle() {
  const { theme, toggleTheme } = useTheme();
  const isDark = theme === "dark";

  const track = (
    <span className="theme-toggle__track">
      <span className="theme-toggle__ambient" aria-hidden />
      <span className="theme-toggle__thumb">
        <span className="theme-toggle__icon theme-toggle__icon--sun" aria-hidden>
          <IconSun />
        </span>
        <span className="theme-toggle__icon theme-toggle__icon--moon" aria-hidden>
          <IconMoon />
        </span>
      </span>
    </span>
  );

  if (isDark) {
    return (
      <button
        type="button"
        className="theme-toggle"
        aria-pressed="true"
        aria-label="Тёмная тема, переключить на светлую"
        onClick={toggleTheme}
      >
        {track}
      </button>
    );
  }

  return (
    <button
      type="button"
      className="theme-toggle"
      aria-pressed="false"
      aria-label="Светлая тема, переключить на тёмную"
      onClick={toggleTheme}
    >
      {track}
    </button>
  );
}
