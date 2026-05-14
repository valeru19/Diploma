/**
 * Корневой layout: фиксированная шапка (навигация, бренд, тема), скрытие шапки при скролле вниз
 * и показ при скролле вверх; контент в `Outlet`. Высота шапки синхронизируется в `--app-header-offset`.
 */
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";

import { AppBrand } from "@/components/AppBrand";
import { ThemeToggle } from "@/components/ThemeToggle";

const SCROLL_DOWN_HIDE_DELTA = 10;
const SCROLL_UP_SHOW_DELTA = 8;
const SCROLL_TOP_ALWAYS_SHOW = 32;

export default function App() {
  const location = useLocation();
  const headerRef = useRef<HTMLElement>(null);
  const lastScrollY = useRef(0);
  const frameLock = useRef(false);
  const [headerScrollHidden, setHeaderScrollHidden] = useState(false);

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
        <nav>
          <NavLink to="/messages" className={({ isActive }) => (isActive ? "active" : "")}>
            Сообщения
          </NavLink>
          <NavLink to="/chats" className={({ isActive }) => (isActive ? "active" : "")}>
            Беседы
          </NavLink>
          <NavLink to="/deliveries" className={({ isActive }) => (isActive ? "active" : "")}>
            Очередь доставки сообщений
          </NavLink>
        </nav>
        <div className="spacer" />
        <ThemeToggle />
      </header>
      <main className="app-main">
        <div key={location.pathname} className="page-outlet-frame">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
