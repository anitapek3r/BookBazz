import { useState } from "react";
import api, { errorMessage } from "../api/client";
import { fillFrom } from "../lib/originFill";
import Modal from "./Modal";
import { translate as t } from "../i18n";

/** "Delete this book?" for one of my books (null = closed). onDone(message) after it was deleted, onDone() if not. */
export default function DeleteDialog({ listing, onDone }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  if (!listing) return <Modal open={false} onClose={() => onDone()} title="" />;

  async function remove() {
    setBusy(true);
    try {
      await api.delete(`/listings/${listing.id}/`);
      onDone(t("“{title}” deleted.", { title: listing.title }));
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal open onClose={() => onDone()} title={t("Delete this book?")}>
      <p>
        <strong>
          <bdi>{listing.title}</bdi>
        </strong>{" "}
        {t("and its photos will be deleted for good. This can't be undone.")}
      </p>
      {(listing.status === "SOLD" || listing.status === "BOUGHT") && (
        <p className="muted">{t("It also won't count in your stats anymore.")}</p>
      )}
      {error && <p className="form-error">{error}</p>}
      <div className="form-actions">
        <button type="button" className="btn btn-ghost" onClick={() => onDone()}>
          {t("Keep it")}
        </button>
        <button
          type="button"
          className="btn btn-danger origin-fill fill-red"
          onPointerEnter={fillFrom}
          onPointerDown={fillFrom}
          onClick={remove}
          disabled={busy}
        >
          {t("Delete")}
        </button>
      </div>
    </Modal>
  );
}
