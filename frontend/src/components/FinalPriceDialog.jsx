import { useEffect, useState } from "react";
import api, { errorMessage } from "../api/client";
import Modal from "./Modal";
import { N_, translate as t } from "../i18n";

/**
 * The final price of one of my books (null = closed): marks it as Sold / Bought, or corrects the price if it already is.
 * onDone(message) after it was saved, onDone() if not.
 */
export default function FinalPriceDialog({ listing, onDone }) {
  const [price, setPrice] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (listing) {
      const before = listing.final_price ?? listing.price;
      setPrice(before != null ? String(Number(before)) : "");
      setError("");
    }
  }, [listing]);
  if (!listing) return <Modal open={false} onClose={() => onDone()} title="" />;
  const selling = listing.library === "SELL";
  const editing = listing.status !== "ACTIVE";
  const action = editing ? t("Edit price") : selling ? t("Mark as sold") : t("Mark as bought");

  async function submit(e) {
    e.preventDefault();
    if (price === "" || Number(price) < 0) return setError(t("Enter the final price (0 or more)."));
    setBusy(true);
    try {
      await api.post(`/listings/${listing.id}/${editing ? "final-price" : "close"}/`, { final_price: price });
      onDone(
        t(
          editing
            ? N_("The price of “{title}” was changed.")
            : selling
              ? N_("“{title}” marked as sold.")
              : N_("“{title}” marked as bought."),
          { title: listing.title },
        ),
      );
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal open onClose={() => onDone()} title={action}>
      <form onSubmit={submit}>
        <p dir="auto">
          <strong>{listing.title}</strong>
          {listing.is_bundle && ` ${t("(bundle of {count})", { count: listing.book_count })}`}
        </p>
        {error && <p className="form-error">{error}</p>}
        <div className="field">
          <label htmlFor="final-price">{selling ? t("Final selling price (₪)") : t("Price you paid (₪)")}</label>
          <input
            id="final-price"
            type="number"
            min="0"
            step="any"
            inputMode="decimal"
            autoFocus
            value={price}
            onChange={(e) => setPrice(e.target.value)}
          />
          <span className="hint">
            {editing
              ? t("Your stats change with it.")
              : t("Counts towards your stats. You can reopen it later if the deal falls through.")}
          </span>
        </div>
        <div className="form-actions">
          <button type="button" className="btn btn-ghost" onClick={() => onDone()}>
            {t("Cancel")}
          </button>
          <button type="submit" className="btn btn-primary" disabled={busy}>
            {editing ? t("Save") : action}
          </button>
        </div>
      </form>
    </Modal>
  );
}
