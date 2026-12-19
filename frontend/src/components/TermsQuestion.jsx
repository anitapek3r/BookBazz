import { useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { errorMessage } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import "../styles/account.css";
import { translate as t } from "../i18n";
import LegalLinks from "./LegalLinks";
import Modal from "./Modal";

// Readable without accepting: the texts themselves, and the page where you can download or delete everything.
const OPEN_PAGES = ["/privacy", "/terms", "/contact", "/account"];

/** For accounts from before the terms, and for everyone after an important change (user.needs_terms). */
export default function TermsQuestion() {
  const { user, acceptTerms, logout } = useAuth();
  const { pathname } = useLocation();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function accept() {
    setBusy(true);
    setError("");
    try {
      await acceptTerms();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal
      required
      open={Boolean(user?.needs_terms && !OPEN_PAGES.includes(pathname))}
      title={t("Our terms and privacy policy")}
    >
      <p>{t("Please read them before you go on:")}</p>
      <p>
        <LegalLinks newTab contact={false} />
      </p>
      <p>{t("By pressing “I accept” you confirm that you are 18 or older and accept both.")}</p>
      {error && (
        <p className="form-error" role="alert">
          {error}
        </p>
      )}
      <div className="account-buttons">
        <button type="button" className="btn btn-primary" onClick={accept} disabled={busy}>
          {t("I accept")}
        </button>
        <button type="button" className="btn" onClick={logout}>
          {t("Log out")}
        </button>
      </div>
      <p className="safety-tips">
        {t("Don't want to accept?")} <Link to="/account">{t("Download your information or delete your account")}</Link>
      </p>
    </Modal>
  );
}
