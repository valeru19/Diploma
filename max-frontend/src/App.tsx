import { NavLink, Outlet, useNavigate } from "react-router-dom";

import { useAuth } from "@/auth/AuthContext";

export default function App() {
  const { isAuthenticated, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate("/auth", { replace: true });
  };

  return (
    <div className="app-shell">
      <header className="app-header">
        <strong>MAX Broadcast</strong>
        <nav>
          <NavLink to="/broadcasts" className={({ isActive }) => (isActive ? "active" : "")}>
            Рассылки
          </NavLink>
          <NavLink to="/messages" className={({ isActive }) => (isActive ? "active" : "")}>
            Сообщения
          </NavLink>
          <NavLink to="/chats" className={({ isActive }) => (isActive ? "active" : "")}>
            Беседы
          </NavLink>
          <NavLink to="/deliveries" className={({ isActive }) => (isActive ? "active" : "")}>
            Доставки
          </NavLink>
        </nav>
        <div className="spacer" />
        {isAuthenticated ? (
          <button className="secondary" onClick={handleLogout}>
            Выйти
          </button>
        ) : (
          <span className="muted">не авторизован</span>
        )}
      </header>
      <main className="app-main">
        <Outlet />
      </main>
    </div>
  );
}
