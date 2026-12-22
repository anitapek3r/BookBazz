import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { useRealtimeState } from "../realtime/RealtimeContext";
import AlertsBell from "./AlertsBell";
import BazzPet from "./BazzPet";
import ConfirmEmailBanner from "./ConfirmEmailBanner";
import Footer from "./Footer";
import { GenderQuestion } from "./GenderSetting";
import LanguageSwitch from "./LanguageSwitch";
import TermsQuestion from "./TermsQuestion";
import Wordmark from "./Wordmark";
import { translate as t } from "../i18n";
import { fillFrom } from "../lib/originFill";

const fill = { className: "origin-fill", onPointerEnter: fillFrom, onPointerDown: fillFrom };

export default function Layout() {
  const { user, logout } = useAuth();
  const { unread } = useRealtimeState();
  const navigate = useNavigate();
  const inChat = useLocation().pathname.startsWith("/messages"); // the chat fills the screen: no footer

  function leave() {
    logout();
    navigate("/"); // the Market is open to visitors: without this, logging out there would look like nothing happened
  }

  return (
    <div className="app">
      <a className="visually-hidden" href="#main">
        {t("Skip to content")}
      </a>
      <header className="topbar">
        <div className="topbar-inner">
          <Link to="/market" className="logo" aria-label={t("BookBazz home")}>
            <Wordmark placement="end" />
          </Link>
          <nav className="nav" aria-label={t("Main")}>
            <NavLink to="/market" {...fill}>
              {t("Market")}
            </NavLink>
            <NavLink to="/profile" title={user?.display_name} {...fill}>
              {t("Profile")}
            </NavLink>
            <NavLink to="/messages" title={t("Messages")} {...fill}>
              <svg className="nav-icon" viewBox="0 0 24 24" width="1.25rem" height="1.25rem" aria-hidden="true">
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
            <LanguageSwitch fill />
            <button type="button" {...fill} className="btn btn-ghost btn-small nav-logout origin-fill" onClick={leave}>
              {t("Log out")}
            </button>
          </nav>
        </div>
      </header>
      <ConfirmEmailBanner />
      <main id="main">
        <Outlet />
      </main>
      {!inChat && <Footer />}
      <BazzPet />
      <TermsQuestion />
      <GenderQuestion />
    </div>
  );
}
