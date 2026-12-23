import { useState } from "react";
import { Link, useLocation } from "react-router-dom";
import api, { errorMessage } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import LanguageSwitch from "../components/LanguageSwitch";
import Wordmark from "../components/Wordmark";
import { fillFrom } from "../lib/originFill";
import "../styles/passwords.css";
import { translate as t } from "../i18n";

/** "Forgot your password?": ask for a link by email, and choose a new password on the page that the link opens. */
function Card({ title, children }) {
  const { user } = useAuth();
  return (
    <div className="link-page">
      <header className="link-page-top">
        <Link to="/" aria-label={t("BookBazz home")}>
          <Wordmark placement="end" />
        </Link>
        <LanguageSwitch />
      </header>
      <main className="panel link-card">
        <h1>{title}</h1>
        {children}
        <p className="link-card-back">
          <Link to="/">{user ? t("Go to the Market") : t("Go to the login page")}</Link>
        </p>
      </main>
    </div>
  );
}

/** Sends a form once per press and keeps how it went: {busy, error, badLink, done, run}. */
function useSend() {
  const [state, setState] = useState({ busy: false, error: "", done: false });
  async function run(send) {
    setState({ busy: true, error: "", done: false });
    try {
      await send();
      setState({ busy: false, error: "", done: true });
    } catch (err) {
      const tooMany = err.response?.status === 429;
      const error = tooMany ? t("Too many tries. Wait an hour and try again.") : errorMessage(err);
      const badLink = err.response?.status === 400 && Boolean(err.response.data?.detail); // not just a weak password
      setState({ busy: false, error, badLink, done: false });
    }
  }
  return { ...state, run };
}

function FormError({ text }) {
  if (!text) return null;
  return (
    <p className="form-error" role="alert">
      {text}
    </p>
  );
}

function SubmitButton({ busy, children }) {
  return (
    <button
      type="submit"
      className="btn btn-primary origin-fill"
      onPointerEnter={fillFrom}
      onPointerDown={fillFrom}
      disabled={busy}
    >
      {busy ? t("One moment…") : children}
    </button>
  );
}

export function ForgotPassword() {
  const [email, setEmail] = useState("");
  const { busy, error, done, run } = useSend();

  function submit(e) {
    e.preventDefault();
    run(() => api.post("/auth/password/forgot/", { email }));
  }

  return (
    <Card title={t("Forgot your password?")}>
      {done ? (
        <p role="status">
          {t(
            "If there is an account with this email, we sent it a link to choose a new password. It works for 1 hour. If it doesn't arrive, look in the spam folder.",
          )}
        </p>
      ) : (
        <form onSubmit={submit}>
          <p className="muted">{t("Write the email of your account and we'll send you a link.")}</p>
          <FormError text={error} />
          <div className="field">
            <label htmlFor="forgot-email">{t("Email")}</label>
            <input
              id="forgot-email"
              type="email"
              autoComplete="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>
          <SubmitButton busy={busy}>{t("Send me a link")}</SubmitButton>
        </form>
      )}
    </Card>
  );
}

/** /reset-password#<key>: the key is after "#", so the browser never sends it to a server by itself. */
export function ResetPassword() {
  const key = useLocation().hash.slice(1);
  const { logout } = useAuth();
  const [password, setPassword] = useState("");
  const { busy, error, badLink, done, run } = useSend();

  function submit(e) {
    e.preventDefault();
    run(async () => {
      await api.post("/auth/password/reset/", { key, password });
      logout(); // a new password ends every login, this browser's too
    });
  }

  return (
    <Card title={t("Choose a new password")}>
      {done ? (
        <p role="status">{t("Your password was changed. You can log in with it now.")}</p>
      ) : (
        <form onSubmit={submit}>
          <FormError text={error} />
          <div className="field">
            <label htmlFor="new-password">{t("New password")}</label>
            <input
              id="new-password"
              type="password"
              autoComplete="new-password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
            <span className="hint">{t("At least 8 characters, not only numbers.")}</span>
          </div>
          <SubmitButton busy={busy}>{t("Save the new password")}</SubmitButton>
          {badLink && (
            <p className="link-card-back">
              <Link to="/forgot-password">{t("Ask for a new link")}</Link>
            </p>
          )}
        </form>
      )}
    </Card>
  );
}
