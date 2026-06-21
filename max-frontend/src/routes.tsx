/**
 * Дерево маршрутов React Router: деканат и контур обучающегося.
 */
import { Navigate, Outlet, createBrowserRouter } from "react-router-dom";

import App from "@/App";
import { AuthProvider, useAuth } from "@/auth/AuthContext";
import { RequireDean, RequireStudent } from "@/auth/RequireRole";
import { homePathForRole } from "@/auth/roleTypes";
import { StudentAppShell } from "@/layouts/StudentAppShell";
import { AuthPage } from "@/pages/AuthPage";
import { ChatsPage } from "@/pages/ChatsPage";
import { CertificateRequestsPage } from "@/pages/dean/CertificateRequestsPage";
import { DeliveriesPage } from "@/pages/DeliveriesPage";
import { DeliveryHistoryPage } from "@/pages/DeliveryHistoryPage";
import { MessagesPage } from "@/pages/MessagesPage";
import { CertificateOrderPage } from "@/pages/student/CertificateOrderPage";
import { MyCertificateRequestsPage } from "@/pages/student/MyCertificateRequestsPage";
import { StudentHomePage } from "@/pages/student/StudentHomePage";
import { StudentInfoPage } from "@/pages/student/StudentInfoPage";

/** Совпадает с `base` в vite.config.ts (без завершающего слэша). */
const basename = import.meta.env.BASE_URL.replace(/\/$/, "");

function HomeRedirect() {
  const { isAuthenticated, isLoading, session } = useAuth();
  if (isLoading) {
    return <p className="muted auth-hint">Загрузка…</p>;
  }
  if (!isAuthenticated) {
    return <Navigate to="/auth" replace />;
  }
  return <Navigate to={homePathForRole(session?.role)} replace />;
}

export const router = createBrowserRouter(
  [
    {
      path: "/",
      element: (
        <AuthProvider>
          <Outlet />
        </AuthProvider>
      ),
      children: [
        { index: true, element: <HomeRedirect /> },
        { path: "auth", element: <AuthPage /> },
        {
          element: <App />,
          children: [
            {
              path: "messages",
              element: (
                <RequireDean>
                  <MessagesPage />
                </RequireDean>
              ),
            },
            {
              path: "chats",
              element: (
                <RequireDean>
                  <ChatsPage />
                </RequireDean>
              ),
            },
            {
              path: "deliveries",
              element: (
                <RequireDean>
                  <DeliveriesPage />
                </RequireDean>
              ),
            },
            {
              path: "deliveries/history",
              element: (
                <RequireDean>
                  <DeliveryHistoryPage />
                </RequireDean>
              ),
            },
            {
              path: "certificate-requests",
              element: (
                <RequireDean>
                  <CertificateRequestsPage />
                </RequireDean>
              ),
            },
          ],
        },
        {
          path: "student",
          element: (
            <RequireStudent>
              <StudentAppShell />
            </RequireStudent>
          ),
          children: [
            { index: true, element: <StudentHomePage /> },
            { path: "order", element: <CertificateOrderPage /> },
            { path: "requests", element: <MyCertificateRequestsPage /> },
            { path: "info", element: <StudentInfoPage /> },
          ],
        },
      ],
    },
  ],
  { basename },
);
