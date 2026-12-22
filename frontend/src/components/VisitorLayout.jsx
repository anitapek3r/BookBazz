import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { translate as t } from "../i18n";
import { fillFrom } from "../lib/originFill";
import Footer from "./Footer";
import LanguageSwitch from "./LanguageSwitch";
import Wordmark from "./Wordmark";

const fill = { className: "origin-fill", onPointerEnter: fillFrom, onPointerDown: fillFrom };

/** The Market, a book and About for visitors without an account. After logging in they come back to the same page. */
export default function VisitorLayout() {
  const { pathname, search } = useLocation();
  const from = pathname + search;
  return (
    <div className="app">
      <a className="visually-hidden" href="#main">
        {t("Skip to content")}
      </a>
      <header className="topbar">
        <div className="topbar-inner">
          <Link to="/" className="logo" aria-label={t("BookBazz home")}>
            <Wordmark placement="end" />
          </Link>
          <nav className="nav" aria-label={t("Main")}>
            <NavLink to="/market" {...fill}>
              {t("Market")}
            </NavLink>
            <LanguageSwitch fill />
            <Link to="/" state={{ from }} {...fill}>
              {t("Log in")}
            </Link>
            <Link to="/" state={{ from, mode: "signup" }} {...fill}>
              {t("Sign up")}
            </Link>
          </nav>
        </div>
      </header>
      <main id="main">
        <Outlet />
      </main>
      <Footer visitor />
    </div>
  );
}
