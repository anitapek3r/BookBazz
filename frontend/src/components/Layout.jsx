import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { useRealtimeState } from "../realtime/RealtimeContext";
import AlertsBell from "./AlertsBell";
import BazzPet from "./BazzPet";
import Footer from "./Footer";
import { GenderQuestion } from "./GenderSetting";
import Icon from "./Icon";
import ProfileMenu from "./ProfileMenu";
import Wordmark from "./Wordmark";
import { translate as t } from "../i18n";
import IntroAfterLogin from "../intro/IntroAfterLogin";
import { fillFrom } from "../lib/originFill";

const fill = { className: "origin-fill", onPointerEnter: fillFrom, onPointerDown: fillFrom };

export default function Layout() {
  const { unread } = useRealtimeState();
  const inChat = useLocation().pathname.startsWith("/messages"); // the chat fills the screen: no footer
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
            <ProfileMenu />
            <NavLink to="/messages" title={t("Messages")} {...fill}>
              <span className="visually-hidden">{t("Messages")}</span>
              <span className="with-count">
                <Icon name="chat" size={20} />
                {unread > 0 && (
                  <span className="badge" aria-label={t("{count} unread", { count: unread })}>
                    {unread > 99 ? "99+" : unread}
                  </span>
                )}
              </span>
            </NavLink>
            <AlertsBell />
          </nav>
        </div>
      </header>
      <main id="main">
        <Outlet />
      </main>
      {!inChat && <Footer />}
      <BazzPet />
      <GenderQuestion />
      <IntroAfterLogin />
    </div>
  );
}
