/**

 * Оболочка контура обучающегося: фиксированная шапка с навигацией (как у деканата).

 */

import { useEffect, useLayoutEffect, useRef, useState } from "react";

import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";



import { useAuth } from "@/auth/AuthContext";

import { AppBrand } from "@/components/AppBrand";

import { NavLinkBadge } from "@/components/NavLinkBadge";

import { ThemeToggle } from "@/components/ThemeToggle";

import { useReadyCertificateRequestCount } from "@/hooks/useCertificateRequestNavBadge";



const SCROLL_DOWN_HIDE_DELTA = 10;

const SCROLL_UP_SHOW_DELTA = 8;

const SCROLL_TOP_ALWAYS_SHOW = 32;



export function StudentAppShell() {

  const { logout } = useAuth();

  const navigate = useNavigate();

  const location = useLocation();

  const headerRef = useRef<HTMLElement>(null);

  const lastScrollY = useRef(0);

  const frameLock = useRef(false);

  const [headerScrollHidden, setHeaderScrollHidden] = useState(false);
  const readyCertificateCount = useReadyCertificateRequestCount(true, location.pathname);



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

          <nav className="app-header__nav" aria-label="Разделы студента">

            <NavLink to="/student" end className={({ isActive }) => (isActive ? "active" : "")}>

              Главная

            </NavLink>

            <NavLink to="/student/order" className={({ isActive }) => (isActive ? "active" : "")}>

              Заказ справки

            </NavLink>

            <NavLink to="/student/requests" className={({ isActive }) => (isActive ? "active" : "")}>
              Мои заявки
              <NavLinkBadge
                count={readyCertificateCount}
                ariaLabel={`Готово к выдаче: ${readyCertificateCount}`}
              />
            </NavLink>

            <NavLink to="/student/info" className={({ isActive }) => (isActive ? "active" : "")}>

              Справочная информация

            </NavLink>

          </nav>

          <div className="app-header__actions">

            <button

              type="button"

              className="secondary btn-hover-danger app-header__logout"

              onClick={() => {

                void logout().then(() => navigate("/auth", { replace: true }));

              }}

            >

              Выйти

            </button>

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


