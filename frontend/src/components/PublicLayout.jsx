import { Link, Outlet } from "react-router-dom";
import "../styles/account.css";
import { translate as t } from "../i18n";
import LanguageSwitch from "./LanguageSwitch";
import LegalLinks from "./LegalLinks";
import Wordmark from "./Wordmark";

/** Pages that visitors without an account can read too. */
export default function PublicLayout() {
  return (
    <div className="link-page">
      <header className="link-page-top">
        <Link to="/" aria-label={t("BookBazz home")}>
          <Wordmark placement="end" />
        </Link>
        <LanguageSwitch />
      </header>
      <main>
        <Outlet />
      </main>
      <footer className="public-foot">
        <Link to="/">{t("Go to the login page")}</Link>
        <LegalLinks />
      </footer>
    </div>
  );
}
