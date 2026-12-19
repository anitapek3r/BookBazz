import { useState } from "react";
import { Link, useLocation } from "react-router-dom";
import api, { errorMessage } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import LanguageSwitch from "../components/LanguageSwitch";
import Wordmark from "../components/Wordmark";
import "../styles/account.css";
import { translate as t } from "../i18n";

/** The small pages outside the login wall: forgotten password, and the links in our emails. */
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

/** Sends a request once per click and keeps its state: {busy, error, done, run}. */
function useRequest() {
  const [state, setState] = useState({ busy: false, error: "", done: null });
  async function run(send) {
    setState({ busy: true, error: "", done: null });
    try {
      const res = await send();
      setState({ busy: false, error: "", done: res ?? true });
    } catch (err) {
      setState({ busy: false, error: errorMessage(err), done: null });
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

export function ForgotPassword() {
  const [email, setEmail] = useState("");
  const { busy, error, done, run } = useRequest();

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
          <button type="submit" className="btn btn-primary" disabled={busy}>
            {busy ? t("One moment…") : t("Send me a link")}
          </button>
        </form>
      )}
    </Card>
  );
}

/** /reset-password#<token>: the token is after "#", so the browser never sends it to a server by itself. */
export function ResetPassword() {
  const token = useLocation().hash.slice(1);
  const { forget } = useAuth();
  const [password, setPassword] = useState("");
  const { busy, error, done, run } = useRequest();

  function submit(e) {
    e.preventDefault();
    run(async () => {
      await api.post("/auth/password/reset/", { token, password });
      forget(); // every session has ended, this browser's too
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
          <button type="submit" className="btn btn-primary" disabled={busy}>
            {busy ? t("One moment…") : t("Save the new password")}
          </button>
          {error && (
            <p>
              <Link to="/forgot-password">{t("Ask for a new link")}</Link>
            </p>
          )}
        </form>
      )}
    </Card>
  );
}

/** /confirm-email#<token>. A button, so that mail programs that open links by themselves don't confirm anything. */
export function ConfirmEmail() {
  const token = useLocation().hash.slice(1);
  const { user, forget, refreshUser } = useAuth();
  const { busy, error, done, run } = useRequest();

  const confirm = () =>
    run(async () => {
      const { data } = await api.post("/auth/email/confirm/", { token });
      if (data.changed)
        forget(); // a new address logs every device out
      else if (user) await refreshUser();
      return data;
    });

  return (
    <Card title={t("Confirm your email")}>
      {done ? (
        <p role="status">
          {done.changed
            ? t("Your new email is confirmed. Use it the next time you log in.")
            : t("Your email is confirmed. You can add books and write to other readers now.")}
        </p>
      ) : (
        <>
          <p>{t("Press the button to confirm that this email address is yours.")}</p>
          <FormError text={error} />
          <button type="button" className="btn btn-primary" onClick={confirm} disabled={busy}>
            {busy ? t("One moment…") : t("Confirm my email")}
          </button>
        </>
      )}
    </Card>
  );
}
