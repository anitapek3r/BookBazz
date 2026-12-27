import { useState } from "react";
import api, { errorMessage } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import Modal from "./Modal";
import { translate as t } from "../i18n";

/**
 * "Contact us": a title and a message, emailed to the owner by the server (POST /api/contact/). The owner's address is
 * never sent to the browser. What was written stays when the window is closed by mistake, until it is sent.
 */
export default function ContactDialog({ open, onClose }) {
  const { user } = useAuth();
  const empty = { title: "", message: "", email: user.is_demo ? "" : user.email }; // the demo's address doesn't exist
  const [letter, setLetter] = useState(empty);
  const [state, setState] = useState({});
  const field = (name) => ({
    id: `contact-${name}`,
    value: letter[name],
    onChange: (e) => setLetter({ ...letter, [name]: e.target.value }),
  });

  function close() {
    setState({});
    onClose();
  }

  async function submit(e) {
    e.preventDefault();
    const filled = {
      ...letter,
      title: letter.title.trim(),
      message: letter.message.trim(),
      email: letter.email.trim(),
    };
    if (!filled.title || !filled.message) return setState({ error: t("Write a title and a message.") });
    if (!filled.email) return setState({ error: t("Write your email, so we can answer you.") });
    setState({ busy: true });
    try {
      await api.post("/contact/", filled);
      setLetter(empty);
      setState({ done: true });
    } catch (err) {
      setState({ error: errorMessage(err) });
    }
  }

  return (
    <Modal open={open} onClose={close} title={t("Contact us")}>
      {state.done ? (
        <>
          <p role="status">{t("Thank you! Your message was sent.")}</p>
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
          <div className="field">
            <label htmlFor="contact-title">{t("Message title")}</label>
            <input type="text" dir="auto" maxLength={120} {...field("title")} />
          </div>
          <div className="field">
            <label htmlFor="contact-message">{t("Message")}</label>
            <textarea dir="auto" rows={6} maxLength={5000} {...field("message")} />
          </div>
          <div className="field">
            <label htmlFor="contact-email">{t("Your email, for the answer")}</label>
            <input type="email" dir="ltr" maxLength={254} {...field("email")} />
          </div>
          <div className="form-actions">
            <button type="button" className="btn btn-ghost" onClick={close}>
              {t("Cancel")}
            </button>
            <button type="submit" className="btn btn-primary" disabled={state.busy}>
              {state.busy ? t("Sending…") : t("Send")}
            </button>
          </div>
        </form>
      )}
    </Modal>
  );
}
