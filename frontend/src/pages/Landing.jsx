import { useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import api, { errorMessage } from "../api/client";
import GenderChoice from "../components/GenderChoice";
import { useAuth } from "../auth/AuthContext";
import Bookshelf from "../components/Bookshelf";
import LanguageSwitch from "../components/LanguageSwitch";
import LegalLinks from "../components/LegalLinks";
import LivingGradient from "../components/LivingGradient";
import Wordmark from "../components/Wordmark";
import "../styles/account.css";
import { fillFrom } from "../lib/originFill";
import "../styles/landing.css";
import { translate as t } from "../i18n";

export default function Landing() {
  const location = useLocation();
  const [mode, setMode] = useState(location.state?.mode === "signup" ? "signup" : "login");
  const [form, setForm] = useState({ display_name: "", email: "", password: "", gender: "" });
  const [accepted, setAccepted] = useState(false); // 18 or older + the terms and the privacy policy
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  // The mascot hides its face while the password box is focused (typing) or under the mouse.
  const [passwordFocused, setPasswordFocused] = useState(false);
  const [passwordHovered, setPasswordHovered] = useState(false);
  const { login, loginDemo, register } = useAuth();
  const navigate = useNavigate();
  // Is there a demo account to try? Asking right away also wakes the free server while the visitor reads the page.
  const [demoAvailable, setDemoAvailable] = useState(false);

  useEffect(() => {
    let alive = true;
    api
      .get("/auth/demo/")
      .then((res) => alive && setDemoAvailable(res.data.available))
      .catch(() => {});
    return () => {
      alive = false;
    };
  }, []);

  async function tryDemo() {
    setError("");
    setBusy(true);
    try {
      await loginDemo();
      navigate(location.state?.from || "/market", { replace: true });
    } catch (err) {
      setError(errorMessage(err, t("Couldn't sign you in.")));
    } finally {
      setBusy(false);
    }
  }

  const update = (e) => setForm({ ...form, [e.target.name]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      if (mode === "login") await login(form.email, form.password);
      else if (!form.gender) {
        setError(t("Choose male or female."));
        return;
      } else if (!accepted) {
        setError(t("Tick the box to accept the terms of use and the privacy policy."));
        return;
      } else await register(form.display_name, form.email, form.password, form.gender, accepted);
      navigate(location.state?.from || "/market", { replace: true });
    } catch (err) {
      setError(
        err.response?.status === 401 ? t("Wrong email or password.") : errorMessage(err, t("Couldn't sign you in.")),
      );
    } finally {
      setBusy(false);
    }
  }

  const signingUp = mode === "signup";

  return (
    <div className="landing">
      <section className="landing-hero">
        <LivingGradient />
        <div className="landing-hero-inner">
          <h1 className="landing-title">
            <Wordmark hiding={passwordFocused || passwordHovered} />
          </h1>
          <p className="landing-lead">
            {t(
              "Sell the books that sit and collect dust at home. Or even better, trade or buy a book that needs a new home.",
            )}
          </p>
          <ul className="landing-points">
            <li>
              <strong>{t("Sell")}</strong> {t("single books or full series.")}
            </li>
            <li>
              <strong>{t("Buy")}</strong> {t("a pre-loved book.")}
            </li>
            <li>
              <strong>{t("Trade")}</strong> {t("books with other users.")}
            </li>
          </ul>
          <Link
            to="/market"
            className="btn landing-browse origin-fill"
            onPointerEnter={fillFrom}
            onPointerDown={fillFrom}
          >
            {t("Browse the books")}
          </Link>
        </div>
        <Bookshelf />
      </section>

      <section className="landing-form-side">
        <LanguageSwitch className="landing-lang" />
        <form className="auth-card" onSubmit={submit} noValidate>
          <div className="auth-tabs" role="tablist" aria-label={t("Log in or sign up")}>
            <button
              type="button"
              role="tab"
              aria-selected={!signingUp}
              className={!signingUp ? "active" : ""}
              onClick={() => {
                setMode("login");
                setError("");
              }}
            >
              {t("Log in")}
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={signingUp}
              className={signingUp ? "active" : ""}
              onClick={() => {
                setMode("signup");
                setError("");
              }}
            >
              {t("Sign up")}
            </button>
          </div>

          <h2>{signingUp ? t("Create your account") : t("Welcome back")}</h2>

          {error && (
            <p className="form-error" role="alert">
              {error}
            </p>
          )}

          {signingUp && (
            <div className="field">
              <label htmlFor="display_name">{t("Your name")}</label>
              <input
                id="display_name"
                name="display_name"
                type="text"
                autoComplete="nickname"
                required
                maxLength={50}
                value={form.display_name}
                onChange={update}
              />
              <span className="hint">{t("Other readers see this name. Your email stays private.")}</span>
            </div>
          )}

          {signingUp && (
            <fieldset className="field">
              <legend>{t("Gender")}</legend>
              <GenderChoice value={form.gender} onChange={(gender) => setForm({ ...form, gender })} required />
              <span className="hint">{t("Only used so Hebrew texts address you correctly.")}</span>
            </fieldset>
          )}

          <div className="field">
            <label htmlFor="email">{t("Email")}</label>
            <input
              id="email"
              name="email"
              type="email"
              autoComplete="email"
              required
              value={form.email}
              onChange={update}
            />
          </div>

          <div className="field">
            <label htmlFor="password">{t("Password")}</label>
            <input
              id="password"
              name="password"
              type="password"
              autoComplete={signingUp ? "new-password" : "current-password"}
              required
              value={form.password}
              onChange={update}
              onFocus={() => setPasswordFocused(true)}
              onBlur={() => setPasswordFocused(false)}
              onMouseEnter={() => setPasswordHovered(true)}
              onMouseLeave={() => setPasswordHovered(false)}
            />
            {signingUp && <span className="hint">{t("At least 8 characters, not only numbers.")}</span>}
          </div>

          {signingUp && (
            <div className="field terms-check">
              <label>
                <input type="checkbox" required checked={accepted} onChange={(e) => setAccepted(e.target.checked)} />
                <span>{t("I'm 18 or older, and I accept the terms of use and the privacy policy.")}</span>
              </label>
              <LegalLinks newTab contact={false} />
            </div>
          )}

          <button
            type="submit"
            className="btn btn-primary auth-submit origin-fill"
            onPointerEnter={fillFrom}
            onPointerDown={fillFrom}
            disabled={busy}
          >
            {busy ? t("One moment…") : signingUp ? t("Create account") : t("Log in")}
          </button>

          {!signingUp && (
            <p className="forgot-link">
              <Link to="/forgot-password">{t("Forgot your password?")}</Link>
            </p>
          )}

          {demoAvailable && (
            <div className="demo-try">
              <span className="demo-try-or">{t("or")}</span>
              <button type="button" className="btn demo-try-btn" onClick={tryDemo} disabled={busy}>
                {t("Try the demo")}
              </button>
              <span className="hint">
                {t("Look around as a demo reader with books, chats and trades. No sign-up needed.")}
              </span>
            </div>
          )}

          {!signingUp && (
            <p className="auth-legal">
              <LegalLinks />
            </p>
          )}
        </form>
      </section>
    </div>
  );
}
