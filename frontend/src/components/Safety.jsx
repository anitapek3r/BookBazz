import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api, { errorMessage } from "../api/client";
import Modal from "./Modal";
import "../styles/safety.css";
import { N_, translate as t } from "../i18n";

const REASONS = [
  ["SPAM", N_("Spam or advertising")],
  ["SCAM", N_("Looks like a scam")],
  ["OFFENSIVE", N_("Offensive")],
  ["OTHER", N_("Something else")],
];
const TITLES = {
  LISTING: N_("Report this book"),
  MESSAGE: N_("Report this message"),
  USER: N_("Report this user"),
};

/** Tell the moderators. `target`: {kind: "LISTING" | "MESSAGE" | "USER", id}, or null when closed. */
export function ReportDialog({ target, onClose }) {
  const [reason, setReason] = useState("");
  const [details, setDetails] = useState("");
  const [state, setState] = useState({});

  function close() {
    setReason("");
    setDetails("");
    setState({});
    onClose();
  }

  async function submit(e) {
    e.preventDefault();
    if (!reason) return setState({ error: t("Choose a reason.") });
    setState({ busy: true });
    try {
      await api.post("/reports/", { ...target, reason, details });
      setState({ done: true });
    } catch (err) {
      setState({ error: errorMessage(err) });
    }
  }

  return (
    <Modal open={Boolean(target)} onClose={close} title={target ? t(TITLES[target.kind]) : ""}>
      {state.done ? (
        <>
          <p role="status">{t("Thank you. A moderator will look at it.")}</p>
          <div className="form-actions">
            <button type="button" className="btn btn-primary" onClick={close}>
              {t("Close")}
            </button>
          </div>
        </>
      ) : (
        <form onSubmit={submit}>
          {state.error && (
            <p className="form-error" role="alert">
              {state.error}
            </p>
          )}
          <fieldset className="field report-reasons">
            <legend>{t("What is wrong?")}</legend>
            {REASONS.map(([value, label]) => (
              <label key={value}>
                <input type="radio" name="reason" checked={reason === value} onChange={() => setReason(value)} />
                {t(label)}
              </label>
            ))}
          </fieldset>
          <div className="field">
            <label htmlFor="report-details">{t("More details (optional)")}</label>
            <textarea
              id="report-details"
              dir="auto"
              rows={3}
              maxLength={1000}
              value={details}
              onChange={(e) => setDetails(e.target.value)}
            />
            <span className="hint">{t("Only the moderators see your report.")}</span>
          </div>
          <div className="form-actions">
            <button type="button" className="btn btn-ghost" onClick={close}>
              {t("Cancel")}
            </button>
            <button type="submit" className="btn btn-primary" disabled={state.busy}>
              {t("Send report")}
            </button>
          </div>
        </form>
      )}
    </Modal>
  );
}

/** Ask, then block. `person`: {id, display_name} or null when closed. */
export function BlockDialog({ person, onClose, onBlocked }) {
  const [state, setState] = useState({});

  async function block() {
    setState({ busy: true });
    try {
      await api.post("/blocks/", { user_id: person.id });
      setState({});
      onBlocked();
    } catch (err) {
      setState({ error: errorMessage(err) });
    }
  }

  return (
    <Modal
      open={Boolean(person)}
      onClose={onClose}
      title={person ? t("Block {name}?", { name: person.display_name }) : ""}
    >
      <p>
        {t(
          "You won't see each other's books, and you can't write or trade with each other. An open trade is cancelled. We don't tell the other side, and you can unblock at any time.",
        )}
      </p>
      {state.error && (
        <p className="form-error" role="alert">
          {state.error}
        </p>
      )}
      <div className="form-actions">
        <button type="button" className="btn btn-ghost" onClick={onClose}>
          {t("Cancel")}
        </button>
        <button type="button" className="btn btn-danger" onClick={block} disabled={state.busy}>
          {t("Block")}
        </button>
      </div>
    </Modal>
  );
}

export function SafetyTips() {
  return (
    <p className="safety-tips">
      <strong>{t("Stay safe:")}</strong>{" "}
      {t("Meet in a public place, look at the book before you pay, and never send money ahead.")}
    </p>
  );
}

/** On my profile: the readers I blocked, to unblock them. Nothing when there are none. */
export function BlockedReaders() {
  const [blocked, setBlocked] = useState([]);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .get("/blocks/")
      .then((res) => setBlocked(res.data))
      .catch(() => {}); // the rest of the profile works without this list
  }, []);

  async function unblock(id) {
    setError("");
    try {
      await api.delete(`/blocks/${id}/`);
      setBlocked((list) => list.filter((b) => b.id !== id));
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  if (blocked.length === 0) return null;
  return (
    <section className="blocked-readers" aria-labelledby="blocked-title">
      <h2 id="blocked-title">{t("Blocked users")}</h2>
      {error && (
        <p className="form-error" role="alert">
          {error}
        </p>
      )}
      <ul>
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
    </section>
  );
}
