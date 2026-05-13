import { Navigate, createBrowserRouter } from "react-router-dom";

import App from "@/App";
import { RequireAuth } from "@/auth/RequireAuth";
import { AuthPage } from "@/pages/AuthPage";
import { BroadcastsPage } from "@/pages/BroadcastsPage";
import { ChatsPage } from "@/pages/ChatsPage";
import { DeliveriesPage } from "@/pages/DeliveriesPage";
import { MessagesPage } from "@/pages/MessagesPage";

export const router = createBrowserRouter([
  {
    path: "/",
    element: <App />,
    children: [
      { index: true, element: <Navigate to="/broadcasts" replace /> },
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
        path: "broadcasts",
        element: (
          <RequireAuth>
            <BroadcastsPage />
          </RequireAuth>
        ),
      },
    ],
  },
]);
