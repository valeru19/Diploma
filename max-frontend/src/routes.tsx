/**
 * Дерево маршрутов React Router: оболочка `App`, публичный `/auth`, защищённые страницы через `RequireAuth`.
 */
import { Navigate, createBrowserRouter } from "react-router-dom";

import App from "@/App";
import { AuthProvider } from "@/auth/AuthContext";
import { RequireAuth } from "@/auth/RequireAuth";
import { AuthPage } from "@/pages/AuthPage";
import { ChatsPage } from "@/pages/ChatsPage";
import { DeliveriesPage } from "@/pages/DeliveriesPage";
import { DeliveryHistoryPage } from "@/pages/DeliveryHistoryPage";
import { MessagesPage } from "@/pages/MessagesPage";

/** Совпадает с `base` в vite.config.ts (без завершающего слэша). */
const basename = import.meta.env.BASE_URL.replace(/\/$/, "");

export const router = createBrowserRouter(
  [
    {
      path: "/",
      element: (
        <AuthProvider>
          <App />
        </AuthProvider>
      ),
      children: [
        { index: true, element: <Navigate to="/messages" replace /> },
        { path: "auth", element: <AuthPage /> },
        {
          path: "messages",
          element: (
            <RequireAuth>
              <MessagesPage />
            </RequireAuth>
          ),
        },
        {
          path: "chats",
          element: (
            <RequireAuth>
              <ChatsPage />
            </RequireAuth>
          ),
        },
        {
          path: "deliveries",
          element: (
            <RequireAuth>
              <DeliveriesPage />
            </RequireAuth>
          ),
        },
        {
          path: "deliveries/history",
          element: (
            <RequireAuth>
              <DeliveryHistoryPage />
            </RequireAuth>
          ),
        },
      ],
    },
  ],
  { basename },
);
