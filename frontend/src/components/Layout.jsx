import { Link, NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { useRealtimeState } from "../realtime/RealtimeContext";
import AlertsBell from "./AlertsBell";
import { GenderQuestion } from "./GenderSetting";
import LanguageSwitch from "./LanguageSwitch";
import Wordmark from "./Wordmark";
import { translate as t } from "../i18n";

export default function Layout() {
  const { user, logout } = useAuth();
  const { unread } = useRealtimeState();
  return (
    <>
      <a className="visually-hidden" href="#main">
        {t("Skip to content")}
      </a>
      <header className="topbar">
        <div className="topbar-inner">
          <Link to="/market" className="logo" aria-label={t("BookBazz home")}>
            <Wordmark placement="end" />
          </Link>
          <nav className="nav" aria-label={t("Main")}>
            <NavLink to="/market">{t("Market")}</NavLink>
            <NavLink to="/messages" title={t("Messages")}>
              <svg className="nav-icon" viewBox="0 0 24 24" width="20" height="20" aria-hidden="true">
                <path
                  d="M4 5h16v11H9l-5 4V5Z"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinejoin="round"
                />
              </svg>
              <span className="nav-label">{t("Messages")}</span>
              {unread > 0 && (
                <span className="badge" aria-label={t("{count} unread", { count: unread })}>
                  {unread > 99 ? "99+" : unread}
                </span>
              )}
            </NavLink>
            <AlertsBell />
            <NavLink to="/profile" title={user?.display_name}>
              {t("Profile")}
            </NavLink>
            <LanguageSwitch />
            <button type="button" className="btn btn-ghost btn-small nav-logout" onClick={logout}>
              {t("Log out")}
            </button>
          </nav>
        </div>
      </header>
      <main id="main">
        <Outlet />
      </main>
      <GenderQuestion />
    </>
  );
}
