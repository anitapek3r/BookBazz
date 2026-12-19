import { useEffect, useState } from "react";
import api, { errorMessage } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import "../styles/account.css";
import { translate as t } from "../i18n";

/** Under the top bar until a new account has confirmed its email (it can look around, but not add or write). */
export default function ConfirmEmailBanner() {
  const { user, refreshUser } = useAuth();
  const [status, setStatus] = useState("");
  const waiting = Boolean(user?.needs_email_confirmation);

  // The link usually opens in another tab: check again when the reader comes back to this one.
  useEffect(() => {
    if (!waiting) return undefined;
    const check = () => refreshUser().catch(() => {});
    window.addEventListener("focus", check);
    return () => window.removeEventListener("focus", check);
  }, [waiting, refreshUser]);

  if (!waiting) return null;

  async function resend() {
    setStatus("");
    try {
      await api.post("/auth/email/resend/");
      setStatus(t("Sent. If it doesn't arrive, look in the spam folder."));
    } catch (err) {
      setStatus(errorMessage(err));
    }
  }

  return (
    <div className="confirm-banner">
      <p>
        {t("Confirm your email to add books and write to other readers. We sent a link to {email}.", {
          email: user.email,
        })}
      </p>
      <button type="button" className="btn btn-small" onClick={resend}>
        {t("Send it again")}
      </button>
      <p role="status">{status}</p>
    </div>
  );
}
