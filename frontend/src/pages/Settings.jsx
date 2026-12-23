import { useState } from "react";
import { Link } from "react-router-dom";
import { errorMessage } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { GenderSetting } from "../components/GenderSetting";
import Icon from "../components/Icon";
import Modal from "../components/Modal";
import { BlockedReaders } from "../components/Safety";
import { fillFrom } from "../lib/originFill";
import "../styles/settings.css";
import { LANGUAGES, useT, translate as t } from "../i18n";

const fill = { onPointerEnter: fillFrom, onPointerDown: fillFrom };

/** /profile/settings: my name, gender, language, password, the readers I blocked, and deleting my account. */
export default function Settings() {
  const { user } = useAuth();
  return (
    <div className="page settings">
      <p className="back-link">
        <Link to="/profile">
          <Icon name="back" className="arrow" /> {t("My profile")}
        </Link>
      </p>
      <h1>{t("Settings")}</h1>
      {user.is_demo && (
        <p className="settings-note">
          {t("This is the demo account, shared by all visitors. Its name and password can't be changed.")}
        </p>
      )}
      <div className="panel">
        <Section id="name" title={t("Name")}>
          <NameSetting />
        </Section>
        <Section id="gender" title={t("Gender")}>
          <GenderSetting />
        </Section>
        <Section id="language" title={t("Language")}>
          <LanguageSetting />
        </Section>
        <Section id="email" title={t("Email")}>
          <p>
            <bdi>{user.email}</bdi>
          </p>
          <p className="hint">{t("You log in with this email. Other readers don't see it.")}</p>
        </Section>
        {!user.is_demo && (
          <Section id="password" title={t("Password")}>
            <PasswordSetting />
          </Section>
        )}
        <Section id="blocked" title={t("Blocked users")}>
          <BlockedReaders />
        </Section>
        {!user.is_demo && (
          <Section id="delete" title={t("Delete my account")}>
            <DeleteSetting />
          </Section>
        )}
      </div>
    </div>
  );
}

function Section({ id, title, children }) {
  return (
    <section className="setting" aria-labelledby={`setting-${id}`}>
      <h2 id={`setting-${id}`}>{title}</h2>
      <div>{children}</div>
    </section>
  );
}

function FormError({ text }) {
  if (!text) return null;
  return (
    <p className="form-error" role="alert">
      {text}
    </p>
  );
}

function PasswordField({ id, label, hint, isNew = false, value, onChange }) {
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        type="password"
        autoComplete={isNew ? "new-password" : "current-password"}
        required
        value={value}
        onChange={(e) => onChange(e.target.value)}
      />
      {hint && <span className="hint">{hint}</span>}
    </div>
  );
}

const tooMany = (err) =>
  err.response?.status === 429 ? t("Too many tries. Wait an hour and try again.") : errorMessage(err);

function NameSetting() {
  const { user, updateUser } = useAuth();
  const [name, setName] = useState(user.display_name);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const changed = name.trim() && name.trim() !== user.display_name;

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const me = await updateUser({ display_name: name });
      setName(me.display_name);
      setSaved(true);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit}>
      <FormError text={error} />
      <div className="setting-line">
        <input
          type="text"
          aria-labelledby="setting-name"
          aria-describedby="name-hint"
          autoComplete="nickname"
          dir="auto"
          maxLength={50}
          required
          disabled={user.is_demo}
          value={name}
          onChange={(e) => {
            setName(e.target.value);
            setSaved(false);
          }}
        />
        <button type="submit" className="btn btn-primary origin-fill" {...fill} disabled={busy || !changed}>
          {t("Save")}
        </button>
      </div>
      <p id="name-hint" className="hint" role="status">
        {saved ? t("Saved.") : t("Other readers see this name.")}
      </p>
    </form>
  );
}

function LanguageSetting() {
  const { lang, setLanguage } = useT();
  return (
    <div className="genre-chips">
      {Object.entries(LANGUAGES).map(([code, { label }]) => (
        <label key={code} className={`chip ${lang === code ? "on" : ""}`} lang={code}>
          <input type="radio" name="site-language" checked={lang === code} onChange={() => setLanguage(code)} />
          {label}
        </label>
      ))}
    </div>
  );
}

function PasswordSetting() {
  const { changePassword } = useAuth();
  const [open, setOpen] = useState(false);
  const [current, setCurrent] = useState("");
  const [password, setPassword] = useState("");
  const [state, setState] = useState({}); // {busy} | {error} | {done}

  function close(next = {}) {
    setOpen(false);
    setCurrent("");
    setPassword("");
    setState(next);
  }

  async function submit(e) {
    e.preventDefault();
    setState({ busy: true });
    try {
      await changePassword(current, password);
      close({ done: true });
    } catch (err) {
      setState({ error: tooMany(err) });
    }
  }

  if (!open)
    return (
      <>
        <button
          type="button"
          className="btn origin-fill fill-green"
          {...fill}
          onClick={() => {
            setState({});
            setOpen(true);
          }}
        >
          {t("Change password")}
        </button>
        {state.done && (
          <p className="hint" role="status">
            {t("Your password was changed. Other devices were logged out.")}
          </p>
        )}
      </>
    );
  return (
    <form onSubmit={submit}>
      <FormError text={state.error} />
      <PasswordField id="current-password" label={t("Current password")} value={current} onChange={setCurrent} />
      <PasswordField
        id="new-password"
        label={t("New password")}
        hint={t("At least 8 characters, not only numbers.")}
        isNew
        value={password}
        onChange={setPassword}
      />
      <div className="setting-line">
        <button
          type="submit"
          className="btn btn-primary origin-fill"
          {...fill}
          disabled={state.busy || !current || !password}
        >
          {state.busy ? t("One moment…") : t("Save the new password")}
        </button>
        <button type="button" className="btn btn-ghost" onClick={() => close()}>
          {t("Cancel")}
        </button>
      </div>
    </form>
  );
}

function DeleteSetting() {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button type="button" className="btn btn-danger origin-fill fill-red" {...fill} onClick={() => setOpen(true)}>
        {t("Delete my account")}
      </button>
      <Modal open={open} onClose={() => setOpen(false)} title={t("Delete your account?")}>
        <DeleteForm onCancel={() => setOpen(false)} />
      </Modal>
    </>
  );
}

function DeleteForm({ onCancel }) {
  const { deleteAccount } = useAuth();
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await deleteAccount(password); // logs out: this page closes
    } catch (err) {
      setError(tooMany(err));
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit}>
      <p>
        {t("Your books, photos, wishlist and every message you wrote will be deleted for good. This can't be undone.")}
      </p>
      <FormError text={error} />
      <PasswordField id="delete-password" label={t("Your password")} value={password} onChange={setPassword} />
      <div className="form-actions">
        <button type="button" className="btn btn-ghost" onClick={onCancel}>
          {t("Keep my account")}
        </button>
        <button type="submit" className="btn btn-danger origin-fill fill-red" {...fill} disabled={busy || !password}>
          {t("Delete my account")}
        </button>
      </div>
    </form>
  );
}
