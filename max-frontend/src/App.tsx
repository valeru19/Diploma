/**
 * Корневой layout: фиксированная шапка (навигация, бренд, тема), скрытие шапки при скролле вниз
 * и показ при скролле вверх; контент в `Outlet`. Высота шапки синхронизируется в `--app-header-offset`.
 */
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";

import { useAuth } from "@/auth/AuthContext";
import { AppBrand } from "@/components/AppBrand";
import { NavLinkBadge } from "@/components/NavLinkBadge";
import { ThemeToggle } from "@/components/ThemeToggle";
import { useAcceptedCertificateRequestCount } from "@/hooks/useCertificateRequestNavBadge";

/** Пороги скролла: скрыть шапку при прокрутке вниз, показать при вверх или у верха страницы. */
const SCROLL_DOWN_HIDE_DELTA = 10;
const SCROLL_UP_SHOW_DELTA = 8;
const SCROLL_TOP_ALWAYS_SHOW = 32;

export default function App() {
  const { isAuthenticated, logout, session } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const isDean = session?.role !== "student";
  const acceptedCertificateCount = useAcceptedCertificateRequestCount(
    isAuthenticated && isDean,
    location.pathname,
  );
  const headerRef = useRef<HTMLElement>(null);
  const lastScrollY = useRef(0);
  const frameLock = useRef(false);
  const [headerScrollHidden, setHeaderScrollHidden] = useState(false);

  /** CSS-переменная для отступа main под фиксированную шапку (меняется при resize / смене маршрута). */
  const syncHeaderOffset = () => {
    const el = headerRef.current;
    if (!el) return;
    const h = Math.ceil(el.getBoundingClientRect().height);
    document.documentElement.style.setProperty("--app-header-offset", `${h}px`);
  };

  useLayoutEffect(() => {
    syncHeaderOffset();
    const el = headerRef.current;
    if (!el || typeof ResizeObserver === "undefined") {
      window.addEventListener("resize", syncHeaderOffset);
      return () => window.removeEventListener("resize", syncHeaderOffset);
    }
    const ro = new ResizeObserver(() => syncHeaderOffset());
    ro.observe(el);
    window.addEventListener("resize", syncHeaderOffset);
    return () => {
      ro.disconnect();
      window.removeEventListener("resize", syncHeaderOffset);
    };
  }, [location.pathname]);

  useEffect(() => {
    setHeaderScrollHidden(false);
    lastScrollY.current = window.scrollY || document.documentElement.scrollTop;
  }, [location.pathname]);

  useEffect(() => {
    lastScrollY.current = window.scrollY || document.documentElement.scrollTop;
    const onScroll = () => {
      if (frameLock.current) return;
      frameLock.current = true;
      requestAnimationFrame(() => {
        frameLock.current = false;
        const y = window.scrollY || document.documentElement.scrollTop;
        const delta = y - lastScrollY.current;
        lastScrollY.current = y;

        if (y <= SCROLL_TOP_ALWAYS_SHOW) {
          setHeaderScrollHidden(false);
          return;
        }
        if (delta > SCROLL_DOWN_HIDE_DELTA) {
          setHeaderScrollHidden(true);
        } else if (delta < -SCROLL_UP_SHOW_DELTA) {
          setHeaderScrollHidden(false);
        }
      });
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  return (
    <div className="app-shell">
      <header
        ref={headerRef}
        className={`app-header${headerScrollHidden ? " app-header--scroll-hidden" : ""}`}
      >
        <AppBrand />
        <div className="app-header__bar">
          <nav className="app-header__nav" aria-label="Разделы">
            <NavLink to="/messages" className={({ isActive }) => (isActive ? "active" : "")}>
              Сообщения
            </NavLink>
            <NavLink to="/chats" className={({ isActive }) => (isActive ? "active" : "")}>
              Беседы
            </NavLink>
            <NavLink to="/deliveries" end className={({ isActive }) => (isActive ? "active" : "")}>
              Очередь доставки
            </NavLink>
            <NavLink to="/deliveries/history" className={({ isActive }) => (isActive ? "active" : "")}>
              История отправки
            </NavLink>
            <NavLink to="/certificate-requests" className={({ isActive }) => (isActive ? "active" : "")}>
              Заявки на справки
              <NavLinkBadge
                count={acceptedCertificateCount}
                ariaLabel={`Новых заявок: ${acceptedCertificateCount}`}
              />
            </NavLink>
          </nav>
          <div className="app-header__actions">
            {isAuthenticated && (
              <button
                type="button"
                className="secondary btn-hover-danger app-header__logout"
                onClick={() => {
                  void logout().then(() => navigate("/auth", { replace: true }));
                }}
              >
                Выйти
              </button>
            )}
            <ThemeToggle />
          </div>
        </div>
      </header>
      <main className="app-main">
        <div key={location.pathname} className="page-outlet-frame">
          <Outlet />
        </div>
      </main>
      <footer className="app-footer" aria-label="О разработчике">
        <span className="app-footer__brand">При поддержке NextCore</span>
        <span className="app-footer__legal muted">ООО «Нексткор»</span>
      </footer>
    </div>
  );
}
