import { useEffect, useState } from "react";
import { onServerWaking } from "../api/client";
import { useT } from "../i18n";
import Mascot from "./Mascot";

/**
 * Shown while the free server wakes up (first visit after 15 quiet minutes: up to a minute), so the site doesn't
 * look broken. Disappears as soon as the server answers.
 */
export default function ServerWaking() {
  const { t } = useT();
  const [waking, setWaking] = useState(false);
  useEffect(() => onServerWaking(setWaking), []);

  if (!waking) return null;
  return (
    <div className="server-waking" role="status">
      <Mascot size={52} />
      <div>
        <strong>{t("Waking up the server…")}</strong>
        <p>{t("This can take up to a minute: BookBazz runs on a free server that naps when nobody is using it.")}</p>
      </div>
      <span className="server-waking-dots" aria-hidden="true">
        <span />
        <span />
        <span />
      </span>
    </div>
  );
}
