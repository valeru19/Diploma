/**
 * Точка входа SPA: тема из `localStorage`, провайдеры темы и авторизации, маршрутизатор.
 * Стили глобальные — `@/styles.css`.
 */
import { StrictMode } from "react";
import ReactDOM from "react-dom/client";
import { RouterProvider } from "react-router-dom";

import { router } from "@/routes";
import { ThemeProvider } from "@/theme/ThemeContext";
import { initThemeFromStorage } from "@/theme/themeStorage";
import "@/styles.css";

initThemeFromStorage();

ReactDOM.createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <ThemeProvider>
      <RouterProvider router={router} />
    </ThemeProvider>
  </StrictMode>,
);
