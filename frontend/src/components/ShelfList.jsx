import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import api, { errorMessage } from "../api/client";
import { translate as t, translatePlural as tn } from "../i18n";
import { LANGUAGES } from "../lib/labels";
import Icon from "./Icon";
import MorphSelect from "./MorphSelect";

const MAX_AT_ONCE = 40; // R19

/**
 * The books read from a photo of a shelf (docs/spiral/turn-2.md): the seller corrects them, unchecks or removes some,
 * adds missing ones, and saves the checked ones as private drafts. onChanged: something was changed by hand, so the
 * page asks before the list is replaced (R24).
 */
export default function ShelfList({ books, onChanged }) {
  const navigate = useNavigate();
  const nextId = useRef(books.length);
  const [rows, setRows] = useState(() => books.map((book, id) => ({ ...book, id, keep: !book.owned })));
  const [missing, setMissing] = useState([]); // ids of the checked rows without a title
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const heading = useRef(null);
  const list = useRef(null);

  useEffect(() => heading.current.focus(), []); // on a phone the list is below the photo; also read out by screen readers

  const kept = rows.filter((row) => row.keep);

  const change = (id, values) => {
    onChanged();
    setRows((all) => all.map((row) => (row.id === id ? { ...row, ...values } : row)));
    if (values.title?.trim() || values.keep === false) setMissing((ids) => ids.filter((m) => m !== id));
  };
  const focusTitle = (id) => list.current.querySelector(`[data-row="${id}"] input[type="text"]`)?.focus();

  function add() {
    onChanged();
    const id = nextId.current++;
    setRows((all) => [...all, { id, keep: true, title: "", author: "", language: rows.at(-1)?.language ?? "" }]);
    setTimeout(() => focusTitle(id)); // when the new row is on the page
  }

  function remove(id) {
    onChanged();
    setRows((all) => all.filter((row) => row.id !== id));
    setMissing((ids) => ids.filter((m) => m !== id));
    heading.current.focus(); // the button that was pressed is gone
  }

  async function save() {
    const empty = kept.filter((row) => !row.title.trim()).map((row) => row.id);
    setMissing(empty);
    setError("");
    if (empty.length) return focusTitle(empty[0]);
    setSaving(true);
    try {
      const books = kept.map(({ title, author, language }) => ({ title, author, language }));
      await api.post("/listings/drafts/", { books });
      navigate("/profile?library=SELL&show=DRAFT");
    } catch (err) {
      setError(errorMessage(err, t("Couldn't save the drafts.")));
      setSaving(false);
    }
  }

  return (
    <section className="shelf-result">
      <h2 ref={heading} tabIndex={-1}>
        {tn("{count} book found", "{count} books found", books.length)}
      </h2>
      <p className="muted">
        {t("The AI can make mistakes, and some books may be missing. Check the list and correct it before you save.")}
      </p>
      <ol ref={list}>
        {rows.map((row, i) => (
          <li key={row.id} data-row={row.id} className={row.keep ? "" : "left-out"}>
            <label className="shelf-check">
              <input type="checkbox" checked={row.keep} onChange={(e) => change(row.id, { keep: e.target.checked })} />
              <span aria-hidden="true">{i + 1}</span>
              <span className="visually-hidden">{t("Save book {n}", { n: i + 1 })}</span>
            </label>
            <input
              type="text"
              dir="auto"
              className="shelf-title"
              value={row.title}
              maxLength={200}
              placeholder={t("Title")}
              aria-label={t("Title of book {n}", { n: i + 1 })}
              aria-invalid={missing.includes(row.id)}
              aria-describedby={missing.includes(row.id) ? `missing-${row.id}` : undefined}
              onChange={(e) => change(row.id, { title: e.target.value })}
            />
            <button
              type="button"
              className="btn btn-ghost btn-small shelf-remove"
              aria-label={t("Remove book {n}", { n: i + 1 })}
              onClick={() => remove(row.id)}
            >
              <Icon name="close" size={18} />
            </button>
            <input
              type="text"
              dir="auto"
              className="shelf-author"
              value={row.author}
              maxLength={120}
              placeholder={t("Author")}
              aria-label={t("Author of book {n}", { n: i + 1 })}
              onChange={(e) => change(row.id, { author: e.target.value })}
            />
            <MorphSelect
              className="shelf-language"
              value={row.language}
              options={LANGUAGES.map(([value, label]) => [value, t(label)])}
              placeholder={t("Language")}
              label={t("Language of book {n}", { n: i + 1 })}
              onChange={(language) => change(row.id, { language })}
            />
            {missing.includes(row.id) && (
              <p id={`missing-${row.id}`} className="shelf-note shelf-missing">
                {t("Write the title, or uncheck this book.")}
              </p>
            )}
            {row.owned && <p className="shelf-note">{t("You already have this book")}</p>}
          </li>
        ))}
      </ol>
      <button type="button" className="btn btn-small" onClick={add}>
        {t("Add a missing book")}
      </button>

      <div className="shelf-save">
        <p className="muted">
          {t("Only you can see drafts. A draft isn't for sale: it still needs a photo, a price and other details.")}
        </p>
        {kept.length > MAX_AT_ONCE && (
          <p className="form-notice" role="status">
            {t("At most {max} books can be saved at once. Uncheck some of them.", { max: MAX_AT_ONCE })}
          </p>
        )}
        {error && (
          <p className="form-error" role="alert">
            {error}
          </p>
        )}
        <button
          type="button"
          className="btn btn-primary"
          onClick={save}
          disabled={saving || !kept.length || kept.length > MAX_AT_ONCE}
        >
          {tn("Save {count} book as a draft", "Save {count} books as drafts", kept.length)}
        </button>
        <Link to="/profile?library=SELL&show=DRAFT">{t("Your drafts")}</Link>
      </div>
    </section>
  );
}
