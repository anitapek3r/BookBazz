import { lazy, Suspense, useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import api, { errorMessage, mediaUrl } from "../api/client";
import CoverPicker from "../components/CoverPicker";
import Spinner from "../components/Spinner";
import NotFound from "./NotFound";
import { CONDITIONS, LANGUAGES } from "../lib/labels";
import "../styles/form.css";

// The barcode library is big (~370 KB): only download it when someone opens the scanner.
const IsbnScanner = lazy(() => import("../components/IsbnScanner"));

const MAX_PHOTOS = 10;
const MAX_MB = 5;
const EMPTY = {
  library: "SELL",
  is_bundle: false,
  title: "",
  author: "",
  condition: "",
  language: "",
  genres: [],
  price: "",
  details: "",
  isbn: "",
  cover_url: "",
  bundle_items: [
    { title: "", author: "" },
    { title: "", author: "" },
  ],
};

/**
 * Add a book or bundle (/profile/add?library=SELL|BUY) or edit one of mine (/listings/:id/edit).
 * Library and single/bundle are chosen once, when adding (the API doesn't allow changing them later).
 */
export default function ListingForm() {
  const { id } = useParams();
  const editing = Boolean(id);
  const [params] = useSearchParams();
  const navigate = useNavigate();

  const [form, setForm] = useState(() => ({ ...EMPTY, library: params.get("library") === "BUY" ? "BUY" : "SELL" }));
  const [genres, setGenres] = useState([]);
  const [newPhotos, setNewPhotos] = useState([]); // [{file, url}] — adding
  const [savedPhotos, setSavedPhotos] = useState([]); // [{id, image}] — editing
  const [loading, setLoading] = useState(editing);
  const [missing, setMissing] = useState(false);
  const [error, setError] = useState("");
  const [detailsNote, setDetailsNote] = useState("");
  const formRef = useRef(form); // latest form, read by the async ISBN-details callback
  useEffect(() => {
    formRef.current = form;
  }, [form]);
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [scannerOpen, setScannerOpen] = useState(false);

  useEffect(() => {
    api.get("/genres/").then((res) => setGenres(res.data));
  }, []);

  useEffect(() => {
    if (!editing) return;
    api
      .get(`/listings/${id}/`)
      .then((res) => {
        const l = res.data;
        setForm({
          library: l.library,
          is_bundle: l.is_bundle,
          title: l.title,
          author: l.author,
          language: l.language,
          genres: l.genres,
          details: l.details,
          isbn: l.isbn,
          cover_url: l.cover_url || "",
          price: l.price ?? "",
          condition: l.condition || "",
          bundle_items: l.bundle_items.length
            ? l.bundle_items.map(({ title, author }) => ({ title, author }))
            : EMPTY.bundle_items,
          status: l.status,
          owner: l.owner,
        });
        setSavedPhotos(l.photos);
      })
      .catch(() => setMissing(true))
      .finally(() => setLoading(false));
  }, [editing, id]);

  // free preview URLs when they're no longer needed
  useEffect(() => () => newPhotos.forEach((p) => URL.revokeObjectURL(p.url)), [newPhotos]);

  const set = (key, value) => setForm((f) => ({ ...f, [key]: value }));
  const onField = (e) => set(e.target.name, e.target.value);
  const wishlist = form.library === "BUY";
  const photoCount = editing ? savedPhotos.length : newPhotos.length;

  const genreSet = useMemo(() => new Set(form.genres.map(Number)), [form.genres]);
  function toggleGenre(gid) {
    set("genres", genreSet.has(gid) ? form.genres.filter((g) => Number(g) !== gid) : [...form.genres, gid]);
  }

  function fillFromIsbn(book) {
    setForm((f) => ({
      ...f,
      isbn: book.isbn,
      title: f.is_bundle ? f.title : book.title || f.title,
      author: book.author || f.author,
      genres: book.genre_ids?.length ? book.genre_ids : f.genres,
    }));
    if (wishlist) {
      setNotice(`Filled in from the barcode: “${book.title}”. Now choose its cover below.`);
      return; // the wishlist has no Details text
    }
    setNotice(`Filled in from the barcode: “${book.title}”. Check the details and add your own photos.`);
    // Then ask for a short "Details" text written from the book's description (AI if available).
    setDetailsNote("Writing the details from the book's description…");
    api
      .get(`/isbn/${book.isbn}/details/`)
      .then(({ data }) => {
        if (!data.details) {
          setDetailsNote("");
          return;
        }
        if (formRef.current.details.trim()) {
          setDetailsNote(""); // never overwrite what the user already wrote
          return;
        }
        setForm((f) => ({ ...f, details: data.details }));
        setDetailsNote(
          data.source === "gemini"
            ? "Written by AI from the book's description. Edit it as you like."
            : "Taken from the book's description. Edit it as you like.",
        );
      })
      .catch(() => setDetailsNote(""));
  }

  // ---------------------------------------------------------------- bundle books
  function setBundleItem(i, key, value) {
    set(
      "bundle_items",
      form.bundle_items.map((b, j) => (j === i ? { ...b, [key]: value } : b)),
    );
  }
  const addBundleItem = () => set("bundle_items", [...form.bundle_items, { title: "", author: "" }]);
  const removeBundleItem = (i) =>
    set(
      "bundle_items",
      form.bundle_items.filter((_, j) => j !== i),
    );

  // ---------------------------------------------------------------- photos
  function checkFiles(files) {
    const tooBig = files.find((f) => f.size > MAX_MB * 1024 * 1024);
    if (tooBig) return `“${tooBig.name}” is bigger than ${MAX_MB} MB.`;
    if (photoCount + files.length > MAX_PHOTOS) return `A listing can have at most ${MAX_PHOTOS} photos.`;
    return "";
  }

  async function addPhotos(e) {
    const files = Array.from(e.target.files || []);
    e.target.value = "";
    if (!files.length) return;
    const problem = checkFiles(files);
    if (problem) return setError(problem);
    setError("");
    if (!editing) {
      setNewPhotos((p) => [...p, ...files.map((file) => ({ file, url: URL.createObjectURL(file) }))]);
      return;
    }
    // editing: upload right away
    setBusy(true);
    try {
      for (const file of files) {
        const data = new FormData();
        data.append("image", file);
        const res = await api.post(`/listings/${id}/photos/`, data);
        setSavedPhotos((p) => [...p, res.data]);
      }
    } catch (err) {
      setError(errorMessage(err, "Couldn't upload the photo."));
    } finally {
      setBusy(false);
    }
  }

  async function removePhoto(index) {
    if (!editing) {
      setNewPhotos((p) => p.filter((_, i) => i !== index));
      return;
    }
    if (!wishlist && savedPhotos.length <= 1)
      return setError("A book for sale needs at least one photo. Add another before removing this one.");
    setBusy(true);
    try {
      await api.delete(`/listings/${id}/photos/${savedPhotos[index].id}/`);
      setSavedPhotos((p) => p.filter((_, i) => i !== index));
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  // ---------------------------------------------------------------- submit
  function validate() {
    if (!form.title.trim()) return form.is_bundle ? "Enter the series name." : "Enter the title.";
    if (!form.author.trim()) return "Enter the author.";
    if (form.is_bundle && form.bundle_items.filter((b) => b.title.trim()).length < 2)
      return "A bundle needs at least 2 books. Enter their titles.";
    if (!wishlist && !form.condition) return "Choose the condition.";
    if (!form.language) return "Choose the language.";
    if (!form.genres.length) return "Choose at least one genre.";
    if (!wishlist && (form.price === "" || Number(form.price) < 0)) return "Enter a price (0 or more).";
    if (!wishlist && photoCount < 1) return "Add at least one photo of your copy.";
    return "";
  }

  async function submit(e) {
    e.preventDefault();
    const problem = validate();
    if (problem) {
      setError(problem);
      window.scrollTo({ top: 0, behavior: "smooth" });
      return;
    }
    setError("");
    setBusy(true);
    const bundleItems = form.bundle_items
      .filter((b) => b.title.trim())
      .map((b) => ({ title: b.title.trim(), author: b.author.trim() }));
    try {
      let listingId = id;
      if (editing && wishlist) {
        // the wishlist form: cover, title, author, genres, language
        await api.patch(`/listings/${id}/`, {
          title: form.title,
          author: form.author,
          language: form.language,
          genres: form.genres,
          cover_url: form.cover_url,
        });
      } else if (editing) {
        await api.patch(`/listings/${id}/`, {
          title: form.title,
          author: form.author,
          condition: form.condition,
          language: form.language,
          genres: form.genres,
          price: form.price,
          details: form.details,
          isbn: form.isbn,
          ...(form.is_bundle ? { bundle_items: bundleItems } : {}),
        });
      } else {
        const data = new FormData();
        const keys = wishlist
          ? ["library", "title", "author", "language", "isbn", "cover_url"]
          : ["library", "title", "author", "condition", "language", "price", "details", "isbn"];
        for (const key of keys) {
          if (form[key] !== "") data.append(key, form[key]);
        }
        data.append("is_bundle", form.is_bundle ? "true" : "false");
        form.genres.forEach((g) => data.append("genres", g));
        newPhotos.forEach((p) => data.append("uploaded_photos", p.file));
        if (form.is_bundle) data.append("bundle_items", JSON.stringify(bundleItems));
        const res = await api.post("/listings/", data);
        listingId = res.data.id;
      }
      navigate(`/listings/${listingId}`);
    } catch (err) {
      setError(errorMessage(err, "Couldn't save the book."));
      window.scrollTo({ top: 0, behavior: "smooth" });
    } finally {
      setBusy(false);
    }
  }

  if (missing) return <NotFound />;
  if (loading) return <Spinner />;
  if (editing && form.status && form.status !== "ACTIVE") {
    return (
      <div className="page form-page">
        <h1>This book is closed</h1>
        <p>It's marked as {form.status === "SOLD" ? "sold" : "bought"}. Reopen it from your profile to edit it.</p>
        <Link to="/profile" className="btn">
          Back to your profile
        </Link>
      </div>
    );
  }

  const photos = editing
    ? savedPhotos.map((p) => ({ key: p.id, url: mediaUrl(p.image) }))
    : newPhotos.map((p, i) => ({ key: p.url + i, url: p.url }));

  return (
    <div className="page form-page">
      <Link to="/profile" className="back-link">
        ← Your profile
      </Link>
      <h1>{editing ? "Edit book" : wishlist ? "Add a book to your wishlist" : "Add a book to sell"}</h1>

      {error && (
        <p className="form-error" role="alert">
          {error}
        </p>
      )}
      {notice && !error && (
        <p className="form-notice" role="status">
          {notice}
        </p>
      )}

      <form className="listing-form" onSubmit={submit} noValidate>
        {!editing && (
          <section className="panel form-section">
            <fieldset className="choice-row">
              <legend>Which library?</legend>
              {[
                ["SELL", "Selling library", "Books you sell"],
                ["BUY", "Wishlist", "Books you want to buy"],
              ].map(([value, label, hint]) => (
                <label key={value} className={`choice ${form.library === value ? "selected" : ""}`}>
                  <input
                    type="radio"
                    name="library"
                    value={value}
                    checked={form.library === value}
                    onChange={() =>
                      setForm((f) => ({ ...f, library: value, is_bundle: value === "BUY" ? false : f.is_bundle }))
                    }
                  />
                  <span className="choice-label">{label}</span>
                  <span className="choice-hint">{hint}</span>
                </label>
              ))}
            </fieldset>

            {!wishlist && (
              <fieldset className="choice-row">
                <legend>One book or a bundle?</legend>
                {[
                  [false, "One book", ""],
                  [true, "Bundle", "A series or set, sold together only"],
                ].map(([value, label, hint]) => (
                  <label key={label} className={`choice ${form.is_bundle === value ? "selected" : ""}`}>
                    <input
                      type="radio"
                      name="is_bundle"
                      checked={form.is_bundle === value}
                      onChange={() => set("is_bundle", value)}
                    />
                    <span className="choice-label">{label}</span>
                    {hint && <span className="choice-hint">{hint}</span>}
                  </label>
                ))}
              </fieldset>
            )}
          </section>
        )}

        <section className="panel form-section">
          <div className="section-head">
            <h2>{form.is_bundle ? "The series" : "The book"}</h2>
            {!form.is_bundle && (
              <button type="button" className="btn btn-small" onClick={() => setScannerOpen(true)}>
                Scan barcode
              </button>
            )}
          </div>

          <div className="field">
            <label htmlFor="title">{form.is_bundle ? "Series name" : "Title"}</label>
            <input
              id="title"
              name="title"
              type="text"
              dir="auto"
              maxLength={200}
              value={form.title}
              onChange={onField}
            />
          </div>
          <div className="field">
            <label htmlFor="author">Author</label>
            <input
              id="author"
              name="author"
              type="text"
              dir="auto"
              maxLength={120}
              value={form.author}
              onChange={onField}
            />
          </div>

          {form.is_bundle && (
            <fieldset className="field bundle-items">
              <legend>Books in the bundle (at least 2)</legend>
              {form.bundle_items.map((b, i) => (
                <div className="bundle-row" key={i}>
                  <span className="bundle-num" aria-hidden="true">
                    {i + 1}
                  </span>
                  <input
                    type="text"
                    dir="auto"
                    aria-label={`Book ${i + 1} title`}
                    placeholder="Title"
                    value={b.title}
                    onChange={(e) => setBundleItem(i, "title", e.target.value)}
                  />
                  <input
                    type="text"
                    dir="auto"
                    aria-label={`Book ${i + 1} author (optional)`}
                    placeholder="Author (optional)"
                    value={b.author}
                    onChange={(e) => setBundleItem(i, "author", e.target.value)}
                  />
                  <button
                    type="button"
                    className="btn btn-ghost btn-small"
                    aria-label={`Remove book ${i + 1}`}
                    disabled={form.bundle_items.length <= 2}
                    onClick={() => removeBundleItem(i)}
                  >
                    ✕
                  </button>
                </div>
              ))}
              <button type="button" className="btn btn-small" onClick={addBundleItem}>
                Add another book
              </button>
            </fieldset>
          )}

          <div className="field-row">
            {!wishlist && (
              <div className="field">
                <label htmlFor="condition">Condition</label>
                <select id="condition" name="condition" value={form.condition} onChange={onField}>
                  <option value="">Choose…</option>
                  {CONDITIONS.map(([v, l]) => (
                    <option key={v} value={v}>
                      {l}
                    </option>
                  ))}
                </select>
              </div>
            )}
            <div className="field">
              <label htmlFor="language">Language</label>
              <select id="language" name="language" value={form.language} onChange={onField}>
                <option value="">Choose…</option>
                {LANGUAGES.map(([v, l]) => (
                  <option key={v} value={v}>
                    {l}
                  </option>
                ))}
              </select>
            </div>
            {!wishlist && (
              <div className="field">
                <label htmlFor="price">Price (₪)</label>
                <input
                  id="price"
                  name="price"
                  type="number"
                  min="0"
                  step="0.5"
                  inputMode="decimal"
                  value={form.price}
                  onChange={onField}
                />
              </div>
            )}
          </div>

          <fieldset className="field">
            <legend>Genres (choose at least one)</legend>
            <div className="genre-chips">
              {genres.map((g) => (
                <label key={g.id} className={`chip ${genreSet.has(g.id) ? "on" : ""}`}>
                  <input type="checkbox" checked={genreSet.has(g.id)} onChange={() => toggleGenre(g.id)} />
                  {g.name}
                </label>
              ))}
            </div>
          </fieldset>

          {!form.is_bundle && !wishlist && (
            <div className="field">
              <label htmlFor="isbn">ISBN (optional)</label>
              <input
                id="isbn"
                name="isbn"
                type="text"
                inputMode="numeric"
                maxLength={20}
                value={form.isbn}
                onChange={onField}
              />
            </div>
          )}

          {!wishlist && (
            <div className="field">
              <label htmlFor="details">Details (optional)</label>
              <textarea
                id="details"
                name="details"
                dir="auto"
                placeholder={
                  wishlist
                    ? "Edition, cover, anything you're looking for"
                    : "Edition, marks, missing pages, signed copy…"
                }
                value={form.details}
                onChange={onField}
                aria-describedby={detailsNote ? "details-note" : undefined}
              />
              {detailsNote && (
                <p id="details-note" className="field-hint">
                  {detailsNote}
                </p>
              )}
            </div>
          )}
        </section>

        {wishlist && (
          <section className="panel form-section">
            <div className="section-head">
              <h2>Cover</h2>
            </div>
            <CoverPicker
              title={form.title}
              author={form.author}
              value={form.cover_url}
              onChange={(url) => set("cover_url", url)}
            />
          </section>
        )}

        <section className="panel form-section">
          <div className="section-head">
            <h2>{wishlist ? "Or upload your own cover photo" : "Photos"}</h2>
            <span className="muted">
              {photoCount} of {MAX_PHOTOS}
            </span>
          </div>
          <p className="hint">
            {wishlist
              ? `Optional, if none of the covers above fit. Max ${MAX_MB} MB.`
              : `At least 1, up to ${MAX_PHOTOS}. The first photo is the cover. Max ${MAX_MB} MB each.`}
          </p>
          <div className="photo-grid">
            {photos.map((p, i) => (
              <figure key={p.key} className="photo-tile">
                <img src={p.url} alt={`Photo ${i + 1}`} />
                {i === 0 && <figcaption className="tag">Cover</figcaption>}
                <button
                  type="button"
                  className="photo-remove"
                  aria-label={`Remove photo ${i + 1}`}
                  onClick={() => removePhoto(i)}
                  disabled={busy}
                >
                  ✕
                </button>
              </figure>
            ))}
            {photoCount < MAX_PHOTOS && (
              <label className="photo-add">
                <span aria-hidden="true">＋</span>
                Add photos
                <input type="file" accept="image/*" multiple onChange={addPhotos} hidden />
              </label>
            )}
          </div>
        </section>

        <div className="form-actions">
          <Link to="/profile" className="btn btn-ghost">
            Cancel
          </Link>
          <button type="submit" className="btn btn-primary" disabled={busy}>
            {busy ? "Saving…" : editing ? "Save changes" : wishlist ? "Add to wishlist" : "Put up for sale"}
          </button>
        </div>
      </form>

      {scannerOpen && (
        <Suspense fallback={null}>
          <IsbnScanner open={scannerOpen} onClose={() => setScannerOpen(false)} onFound={fillFromIsbn} />
        </Suspense>
      )}
    </div>
  );
}
