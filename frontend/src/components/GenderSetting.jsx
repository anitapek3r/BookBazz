import { useState } from "react";
import { errorMessage } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { useT } from "../i18n";
import GenderChoice from "./GenderChoice";
import Modal from "./Modal";

/** On my settings page: change my gender (only changes how Hebrew texts address me). Saved as soon as it's clicked. */
export function GenderSetting() {
  const { user, updateUser } = useAuth();
  const { t } = useT();
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);

  async function choose(gender) {
    setBusy(true);
    setStatus("");
    try {
      await updateUser({ gender });
      setStatus(t("Saved."));
    } catch (err) {
      setStatus(errorMessage(err, t("Couldn't save your choice.")));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div role="group" aria-label={t("Gender")}>
      <GenderChoice name="gender-setting" value={user.gender} onChange={choose} disabled={busy} />
      <p className="hint" role="status">
        {status || t("Only used so Hebrew texts address you correctly.")}
      </p>
    </div>
  );
}

/**
 * Accounts made before the gender choice existed have none: ask once after logging in. Closing it is fine;
 * it asks again next visit (until then Hebrew uses the masculine form).
 */
export function GenderQuestion() {
  const { user, updateUser } = useAuth();
  const { t } = useT();
  const [closed, setClosed] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function choose(gender) {
    setBusy(true);
    setError("");
    try {
      await updateUser({ gender });
    } catch (err) {
      setError(errorMessage(err, t("Couldn't save your choice.")));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal
      open={Boolean(user && !user.gender && !closed)}
      onClose={() => setClosed(true)}
      title={t("One quick question")}
    >
      <fieldset className="field gender-question">
        <legend>{t("How should we address you? It only changes how Hebrew texts are written.")}</legend>
        <GenderChoice name="gender-question" value="" onChange={choose} disabled={busy} />
      </fieldset>
      {error && (
        <p className="form-error" role="alert">
          {error}
        </p>
      )}
    </Modal>
  );
}
