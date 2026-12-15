import { useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { errorMessage } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import Wordmark from "../components/Wordmark";
import "../styles/landing.css";

export default function Landing() {
  const [mode, setMode] = useState("login"); // "login" | "signup"
  const [form, setForm] = useState({ display_name: "", email: "", password: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  // The mascot hides its face while the password box is focused (typing) or under the mouse.
  const [passwordFocused, setPasswordFocused] = useState(false);
  const [passwordHovered, setPasswordHovered] = useState(false);
  const { login, register } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const update = (e) => setForm({ ...form, [e.target.name]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      if (mode === "login") await login(form.email, form.password);
      else await register(form.display_name, form.email, form.password);
      navigate(location.state?.from || "/market", { replace: true });
    } catch (err) {
      setError(err.response?.status === 401 ? "Wrong email or password." : errorMessage(err, "Couldn't sign you in."));
    } finally {
      setBusy(false);
    }
  }

  const signingUp = mode === "signup";

  return (
    <div className="landing">
      <section className="landing-hero">
        <div className="landing-hero-inner">
          <h1 className="landing-title">
            <Wordmark hiding={passwordFocused || passwordHovered} />
          </h1>
          <p className="landing-lead">
            Sell the books that sit and collect dust at home. Or even better, trade or buy a book that needs a new home.
          </p>
          <ul className="landing-points">
            <li>
              <strong>Sell</strong> single books or full series.
            </li>
            <li>
              <strong>Buy</strong> a pre-loved book.
            </li>
            <li>
              <strong>Trade</strong> books with other users.
            </li>
          </ul>
        </div>
      </section>

      <section className="landing-form-side">
        <form className="auth-card" onSubmit={submit} noValidate>
          <div className="auth-tabs" role="tablist" aria-label="Log in or sign up">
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
              Log in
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
              Sign up
            </button>
          </div>

          <h2>{signingUp ? "Create your account" : "Welcome back"}</h2>

          {error && (
            <p className="form-error" role="alert">
              {error}
            </p>
          )}

          {signingUp && (
            <div className="field">
              <label htmlFor="display_name">Your name</label>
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
              <span className="hint">Other readers see this name. Your email stays private.</span>
            </div>
          )}

          <div className="field">
            <label htmlFor="email">Email</label>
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
            <label htmlFor="password">Password</label>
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
            {signingUp && <span className="hint">At least 8 characters, not only numbers.</span>}
          </div>

          <button type="submit" className="btn btn-primary auth-submit" disabled={busy}>
            {busy ? "One moment…" : signingUp ? "Create account" : "Log in"}
          </button>
        </form>
      </section>
    </div>
  );
}
