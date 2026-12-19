import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api, { errorMessage } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import Modal from "../components/Modal";
import "../styles/account.css";
import { translate as t } from "../i18n";

/** /account: email, password, devices, blocked users, my data, deleting the account. */
export default function Account() {
  const { user } = useAuth();
  return (
    <div className="page account">
      <h1>{t("Account settings")}</h1>
      {user.is_demo ? (
        <p className="notice">
          {t("This is the shared demo account, so its email and password can't be changed and it can't be deleted.")}
        </p>
      ) : (
        <>
          <EmailSection />
          <PasswordSection />
          <DevicesSection />
        </>
      )}
      <BlockedSection />
      <DataSection />
      {!user.is_demo && <DeleteSection />}
    </div>
  );
}

function Section({ title, children }) {
  return (
    <section className="account-section">
      <h2>{title}</h2>
      <div>{children}</div>
    </section>
  );
}

function Message({ error, ok }) {
  if (error)
    return (
      <p className="form-error" role="alert">
        {error}
      </p>
    );
  return ok ? (
    <p className="notice" role="status">
      {ok}
    </p>
  ) : null;
}

function PasswordField({ id, label, value, onChange, autoComplete = "current-password", hint }) {
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        type="password"
        autoComplete={autoComplete}
        required
        value={value}
        onChange={(e) => onChange(e.target.value)}
      />
      {hint && <span className="hint">{hint}</span>}
    </div>
  );
}

function EmailSection() {
  const { user } = useAuth();
  const [open, setOpen] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [state, setState] = useState({});

  async function submit(e) {
    e.preventDefault();
    setState({ busy: true });
    try {
      await api.post("/auth/email/change/", { email, password });
      setState({ ok: t("We sent a link to {email}. Your email changes when you open it.", { email }) });
      setOpen(false);
      setPassword("");
    } catch (err) {
      setState({ error: errorMessage(err) });
    }
  }

  return (
    <Section title={t("Email")}>
      <p>
        <bdi>{user.email}</bdi> {user.email_confirmed && <span className="tag">{t("Confirmed")}</span>}
      </p>
      <Message {...state} />
      {open ? (
        <form onSubmit={submit}>
          <div className="field">
            <label htmlFor="new-email">{t("New email")}</label>
            <input
              id="new-email"
              type="email"
              autoComplete="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>
          <PasswordField id="email-password" label={t("Your password")} value={password} onChange={setPassword} />
          <div className="account-buttons">
            <button type="submit" className="btn btn-primary" disabled={state.busy}>
              {t("Send the link")}
            </button>
            <button type="button" className="btn btn-ghost" onClick={() => setOpen(false)}>
              {t("Cancel")}
            </button>
          </div>
        </form>
      ) : (
        <button type="button" className="btn" onClick={() => setOpen(true)}>
          {t("Change email")}
        </button>
      )}
    </Section>
  );
}

function PasswordSection() {
  const { changePassword } = useAuth();
  const [open, setOpen] = useState(false);
  const [current, setCurrent] = useState("");
  const [password, setPassword] = useState("");
  const [state, setState] = useState({});

  async function submit(e) {
    e.preventDefault();
    setState({ busy: true });
    try {
      await changePassword(current, password);
      setState({ ok: t("Your password was changed. Other devices were logged out.") });
      setOpen(false);
      setCurrent("");
      setPassword("");
    } catch (err) {
      setState({ error: errorMessage(err) });
    }
  }

  return (
    <Section title={t("Password")}>
      <Message {...state} />
      {open ? (
        <form onSubmit={submit}>
          <PasswordField id="current-password" label={t("Current password")} value={current} onChange={setCurrent} />
          <PasswordField
            id="next-password"
            label={t("New password")}
            value={password}
            onChange={setPassword}
            autoComplete="new-password"
            hint={t("At least 8 characters, not only numbers.")}
          />
          <div className="account-buttons">
            <button type="submit" className="btn btn-primary" disabled={state.busy}>
              {t("Save the new password")}
            </button>
            <button type="button" className="btn btn-ghost" onClick={() => setOpen(false)}>
              {t("Cancel")}
            </button>
          </div>
        </form>
      ) : (
        <button type="button" className="btn" onClick={() => setOpen(true)}>
          {t("Change password")}
        </button>
      )}
    </Section>
  );
}

function DevicesSection() {
  const { forget } = useAuth();
  const [error, setError] = useState("");

  async function logoutEverywhere() {
    try {
      await api.post("/auth/logout-all/");
      forget();
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  return (
    <Section title={t("Devices")}>
      <p className="muted">{t("Lost a phone, or forgot to log out somewhere? This ends every session, here too.")}</p>
      <Message error={error} />
      <button type="button" className="btn" onClick={logoutEverywhere}>
        {t("Log out on all devices")}
      </button>
    </Section>
  );
}

function BlockedSection() {
  const [blocked, setBlocked] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .get("/blocks/")
      .then((res) => setBlocked(res.data))
      .catch((err) => setError(errorMessage(err)));
  }, []);

  async function unblock(id) {
    try {
      await api.delete(`/blocks/${id}/`);
      setBlocked((list) => list.filter((b) => b.id !== id));
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  return (
    <Section title={t("Blocked users")}>
      <Message error={error} />
      {blocked?.length === 0 && <p className="muted">{t("You haven't blocked anyone.")}</p>}
      {blocked?.length > 0 && (
        <ul className="blocked-list">
          {blocked.map((b) => (
            <li key={b.id}>
              <Link to={`/users/${b.id}`} dir="auto">
                {b.display_name}
              </Link>
              <button type="button" className="btn btn-small" onClick={() => unblock(b.id)}>
                {t("Unblock")}
              </button>
            </li>
          ))}
        </ul>
      )}
    </Section>
  );
}

function DataSection() {
  const [error, setError] = useState("");

  async function download() {
    setError("");
    try {
      const { data } = await api.get("/auth/account/export/");
      const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
      const link = document.createElement("a");
      link.href = url;
      link.download = "bookbazz-my-data.json";
      link.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  return (
    <Section title={t("My data")}>
      <p className="muted">{t("A file with your account, your books and the messages you sent.")}</p>
      <Message error={error} />
      <button type="button" className="btn" onClick={download}>
        {t("Download my data")}
      </button>
    </Section>
  );
}

function DeleteSection() {
  const { forget } = useAuth();
  const [open, setOpen] = useState(false);
  const [password, setPassword] = useState("");
  const [state, setState] = useState({});

  async function remove(e) {
    e.preventDefault();
    setState({ busy: true });
    try {
      await api.post("/auth/account/delete/", { password });
      forget();
    } catch (err) {
      setState({ error: errorMessage(err) });
    }
  }

  return (
    <Section title={t("Delete my account")}>
      <p className="muted">{t("Your books, photos, wishlist and messages are deleted for good.")}</p>
      <button type="button" className="btn btn-danger" onClick={() => setOpen(true)}>
        {t("Delete my account")}
      </button>
      <Modal open={open} onClose={() => setOpen(false)} title={t("Delete your account?")}>
        <form onSubmit={remove}>
          <p>
            {t(
              "Your books, photos, wishlist and every message you wrote will be deleted for good. This can't be undone.",
            )}
          </p>
          <Message error={state.error} />
          <PasswordField id="delete-password" label={t("Your password")} value={password} onChange={setPassword} />
          <div className="form-actions">
            <button type="button" className="btn btn-ghost" onClick={() => setOpen(false)}>
              {t("Keep my account")}
            </button>
            <button type="submit" className="btn btn-danger" disabled={state.busy}>
              {t("Delete my account")}
            </button>
          </div>
        </form>
      </Modal>
    </Section>
  );
}
