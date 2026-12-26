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
  const [traded, setTraded] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (listing) {
      const before = listing.traded ? null : (listing.final_price ?? listing.price);
      setTraded(listing.traded);
      setPrice(before != null ? String(Number(before)) : "");
      setError("");
    }
  }, [listing]);
  if (!listing) return <Modal open={false} onClose={() => onDone()} title="" />;
  const selling = listing.library === "SELL";
  const editing = listing.status !== "ACTIVE";
  const title = editing ? t("Edit price") : selling ? t("Mark as sold") : t("Mark as bought");
  const action = editing ? t("Save") : traded ? t("Mark as traded") : title;

  async function submit(e) {
    e.preventDefault();
    if (!traded && (price === "" || Number(price) < 0)) return setError(t("Enter the final price (0 or more)."));
    setBusy(true);
    try {
      await api.post(
        `/listings/${listing.id}/${editing ? "final-price" : "close"}/`,
        traded ? { traded } : { final_price: price },
      );
      onDone(
        t(
          traded
            ? N_("“{title}” marked as traded.")
            : editing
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
    <Modal open onClose={() => onDone()} title={title}>
      <form onSubmit={submit}>
        <p dir="auto">
          <strong>{listing.title}</strong>
          {listing.is_bundle && ` ${t("(bundle of {count})", { count: listing.book_count })}`}
        </p>
        {error && <p className="form-error">{error}</p>}
        <label className="check price-traded">
          <input
            type="checkbox"
            checked={traded}
            onChange={(e) => {
              setTraded(e.target.checked);
              setError("");
            }}
          />
          {t("I traded this book for another one")}
        </label>
        {traded ? (
          <p className="hint">{t("No price needed. It counts as a book in your stats, but not as money.")}</p>
        ) : (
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
        )}
        <div className="form-actions">
          <button type="button" className="btn btn-ghost" onClick={() => onDone()}>
            {t("Cancel")}
          </button>
          <button type="submit" className="btn btn-primary" disabled={busy}>
            {action}
          </button>
        </div>
      </form>
    </Modal>
  );
}
