import { Link, NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { useRealtimeState } from "../realtime/RealtimeContext";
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
            <NavLink to="/messages">
              {t("Messages")}
              {unread > 0 && (
                <span className="badge" aria-label={t("{count} unread", { count: unread })}>
                  {unread > 99 ? "99+" : unread}
                </span>
              )}
            </NavLink>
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
