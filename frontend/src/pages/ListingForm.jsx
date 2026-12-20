import Icon from "../components/Icon";
import { lazy, Suspense, useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import api, { errorMessage, mediaUrl } from "../api/client";
import CoverPicker from "../components/CoverPicker";
import Spinner from "../components/Spinner";
import { chosenLanguages, LanguageChips, OtherLanguages, toggleLanguage } from "../components/WishLanguages";
import NotFound from "./NotFound";
import { CONDITIONS, LANGUAGES, conditionLabel, genreLabel, languageLabel, sortGenres } from "../lib/labels";
import "../styles/form.css";
import { N_, translate as t } from "../i18n";
import { rotatePhoto } from "../lib/rotatePhoto";

// The barcode library is big (~370 KB): only download it when someone opens the scanner.
const IsbnScanner = lazy(() => import("../components/IsbnScanner"));
const BackgroundPicker = lazy(() => import("../components/BackgroundPicker"));

/** Start on the photos already, so the background window opens with the book cut out. Nothing to say if it fails. */
const getBackgroundsReady = (photos) =>
  import("../background").then((background) => background.getReady(photos)).catch(() => {});

const MAX_PHOTOS = 10;
const MAX_MB = 5;
const EMPTY = {
  library: "SELL",
  is_bundle: false,
  title: "",
  author: "",
  condition: "",
  language: "",
  translations: [], // wishlist: the other languages, [{language, title, author}]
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

let lastPhotoId = 0;
/** A photo picked on this device, not uploaded yet. */
function newPhoto(file) {
  return { id: ++lastPhotoId, original: file, degrees: 0, file, url: URL.createObjectURL(file) };
}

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
  const [newPhotos, setNewPhotos] = useState([]); // [{id, original, degrees, file, url}] — adding
  const [savedPhotos, setSavedPhotos] = useState([]); // [{id, image}] — editing
  const [backgroundOf, setBackgroundOf] = useState(null); // index of the photo in the background window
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
          translations: l.translations,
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
        if (l.library === "SELL") getBackgroundsReady([]);
      })
      .catch(() => setMissing(true))
      .finally(() => setLoading(false));
  }, [editing, id]);

  // free the preview URLs when leaving the page (a removed or turned photo frees its own)
  const previews = useRef(newPhotos);
  useEffect(() => {
    previews.current = newPhotos;
  }, [newPhotos]);
  useEffect(() => () => previews.current.forEach((p) => URL.revokeObjectURL(p.url)), []);

  const set = (key, value) => setForm((f) => ({ ...f, [key]: value }));
  const onField = (e) => set(e.target.name, e.target.value);
  const wishlist = form.library === "BUY";
  const severalLanguages = wishlist && chosenLanguages(form).length > 1;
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
    setNotice(
      t("Filled in from the barcode: “{title}”. Check the details and add your own photos.", { title: book.title }),
    );
    // Then ask for a short "Details" text written from the book's description (AI if available).
    setDetailsNote(t("Writing the details from the book's description…"));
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
            ? t("Written by AI from the book's description. Edit it as you like.")
            : t("Taken from the book's description. Edit it as you like."),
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
    if (tooBig) return t("“{name}” is bigger than {mb} MB.", { name: tooBig.name, mb: MAX_MB });
    if (photoCount + files.length > MAX_PHOTOS)
      return t("A listing can have at most {max} photos.", { max: MAX_PHOTOS });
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
      setNewPhotos((p) => [...p, ...files.map((file) => newPhoto(file))]);
      if (!wishlist) getBackgroundsReady(files);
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
      setError(errorMessage(err, t("Couldn't upload the photo.")));
    } finally {
      setBusy(false);
    }
  }

  async function removePhoto(index) {
    if (!editing) {
      URL.revokeObjectURL(newPhotos[index].url);
      setNewPhotos((p) => p.filter((_, i) => i !== index));
      return;
    }
    if (!wishlist && savedPhotos.length <= 1)
      return setError(t("A book for sale needs at least one photo. Add another before removing this one."));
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

  /** The first photo is the cover: move this one to the front. */
  async function makeCover(index) {
    if (!editing) {
      setNewPhotos((p) => [p[index], ...p.filter((_, i) => i !== index)]);
      return;
    }
    setError("");
    setBusy(true);
    try {
      const { data } = await api.post(`/listings/${id}/photos/${savedPhotos[index].id}/cover/`);
      setSavedPhotos((p) => data.map((photo) => ({ source: p.find((o) => o.id === photo.id)?.source, ...photo })));
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  /** Turn a photo a quarter to the right: in the browser before it's uploaded, on the server once it's saved. */
  async function rotate(index) {
    setError("");
    setBusy(true);
    try {
      if (editing) {
        const { data } = await api.post(`/listings/${id}/photos/${savedPhotos[index].id}/rotate/`);
        setSavedPhotos((p) => p.map((photo) => (photo.id === data.id ? data : photo)));
      } else {
        const photo = newPhotos[index]; // turned: the photo from before the new background no longer fits it
        const degrees = (photo.degrees + 90) % 360;
        const file = await rotatePhoto(photo.original, degrees);
        const turned = { ...photo, degrees, file, source: null, url: URL.createObjectURL(file) };
        setNewPhotos((p) => p.map((other) => (other.id === photo.id ? turned : other)));
        URL.revokeObjectURL(photo.url);
        if (!wishlist) getBackgroundsReady([file]);
      }
    } catch (err) {
      setError(errorMessage(err, t("Couldn't rotate this photo.")));
    } finally {
      setBusy(false);
    }
  }

  /** The photo for the background window: the one from before an earlier change, so nothing is cut out twice. */
  async function photoForBackground(index) {
    const photo = editing ? savedPhotos[index] : newPhotos[index];
    if (photo.source) return photo.source;
    if (!editing) return photo.file;
    // not from the browser's cache: that copy may lack the permission to be read by a script
    const res = await fetch(mediaUrl(photo.image), { cache: "reload" });
    if (!res.ok) throw new Error(`photo ${res.status}`);
    return res.blob();
  }

  async function replacePhoto(index, blob, source) {
    const file = new File([blob], "book.jpg", { type: blob.type });
    const swap = (changes) => (photos) => photos.map((p, i) => (i === index ? { ...p, ...changes } : p));
    setError("");
    try {
      if (editing) {
        const data = new FormData();
        data.append("image", file);
        const res = await api.patch(`/listings/${id}/photos/${savedPhotos[index].id}/`, data);
        setSavedPhotos(swap({ ...res.data, source }));
      } else {
        URL.revokeObjectURL(newPhotos[index].url);
        setNewPhotos(swap({ file, original: file, degrees: 0, source, url: URL.createObjectURL(file) }));
      }
    } catch (err) {
      setError(errorMessage(err, t("Couldn't upload the photo.")));
    }
    setBackgroundOf(null);
  }

  // ---------------------------------------------------------------- submit
  function validate() {
    if (!form.title.trim()) return form.is_bundle ? t("Enter the series name.") : t("Enter the title.");
    if (!form.author.trim()) return t("Enter the author.");
    if (form.is_bundle && form.bundle_items.filter((b) => b.title.trim()).length < 2)
      return t("A bundle needs at least 2 books. Enter their titles.");
    if (!wishlist && !form.condition) return t("Choose the condition.");
    if (!form.language) return wishlist ? t("Choose at least one language.") : t("Choose the language.");
    if (!form.genres.length) return t("Choose at least one genre.");
    if (!wishlist && (form.price === "" || Number(form.price) < 0)) return t("Enter a price (0 or more).");
    if (!wishlist && photoCount < 1) return t("Add at least one photo of your copy.");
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
        // the wishlist form: cover, title, author, genres, languages
        await api.patch(`/listings/${id}/`, {
          title: form.title,
          author: form.author,
          language: form.language,
          translations: form.translations,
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
        if (wishlist && form.translations.length) data.append("translations", JSON.stringify(form.translations));
        data.append("is_bundle", form.is_bundle ? "true" : "false");
        form.genres.forEach((g) => data.append("genres", g));
        newPhotos.forEach((p) => data.append("uploaded_photos", p.file));
        if (form.is_bundle) data.append("bundle_items", JSON.stringify(bundleItems));
        const res = await api.post("/listings/", data);
        listingId = res.data.id;
      }
      navigate(`/listings/${listingId}`);
    } catch (err) {
      setError(errorMessage(err, t("Couldn't save the book.")));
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
        <h1>{t("This book is closed")}</h1>
        <p>
          {form.status === "SOLD"
            ? t("It's marked as sold. Reopen it from your profile to edit it.")
            : t("It's marked as bought. Reopen it from your profile to edit it.")}
        </p>
        <Link to="/profile" className="btn">
          {t("Back to your profile")}
        </Link>
      </div>
    );
  }

  const photos = editing
    ? savedPhotos.map((p) => ({ key: p.id, url: mediaUrl(p.image) }))
    : newPhotos.map((p) => ({ key: p.id, url: p.url }));

  return (
    <div className="page form-page">
      <Link to="/profile" className="back-link">
        <Icon name="back" className="arrow" /> {t("Your profile")}
      </Link>
      <h1>{editing ? t("Edit book") : wishlist ? t("Add a book to your wishlist") : t("Add a book to sell")}</h1>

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
              <legend>{t("Which library?")}</legend>
              {[
                ["SELL", N_("Selling library"), N_("Books you sell")],
                ["BUY", N_("Wishlist"), N_("Books you want to buy")],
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
                  <span className="choice-label">{t(label)}</span>
                  <span className="choice-hint">{t(hint)}</span>
                </label>
              ))}
            </fieldset>

            {!wishlist && (
              <fieldset className="choice-row">
                <legend>{t("One book or a bundle?")}</legend>
                {[
                  [false, N_("One book"), ""],
                  [true, N_("Bundle"), N_("A series or set, sold together only")],
                ].map(([value, label, hint]) => (
                  <label key={label} className={`choice ${form.is_bundle === value ? "selected" : ""}`}>
                    <input
                      type="radio"
                      name="is_bundle"
                      checked={form.is_bundle === value}
                      onChange={() => set("is_bundle", value)}
                    />
                    <span className="choice-label">{t(label)}</span>
                    {hint && <span className="choice-hint">{t(hint)}</span>}
                  </label>
                ))}
              </fieldset>
            )}
          </section>
        )}

        <section className="panel form-section">
          <div className="section-head">
            <h2>{form.is_bundle ? t("The series") : t("The book")}</h2>
            {!form.is_bundle && !wishlist && (
              <button type="button" className="btn btn-small" onClick={() => setScannerOpen(true)}>
                {t("Scan barcode")}
              </button>
            )}
          </div>

          {wishlist && (
            <LanguageChips form={form} onToggle={(code) => setForm((f) => ({ ...f, ...toggleLanguage(f, code) }))} />
          )}

          <div className={severalLanguages ? "wish-language" : undefined}>
            <div className="field">
              <label htmlFor="title">
                {form.is_bundle
                  ? t("Series name")
                  : severalLanguages
                    ? t("Title ({language})", { language: languageLabel(form.language) })
                    : t("Title")}
              </label>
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
              <label htmlFor="author">
                {severalLanguages ? t("Author ({language})", { language: languageLabel(form.language) }) : t("Author")}
              </label>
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
          </div>

          {wishlist && (
            <OtherLanguages translations={form.translations} onChange={(list) => set("translations", list)} />
          )}

          {form.is_bundle && (
            <fieldset className="field bundle-items">
              <legend>{t("Books in the bundle (at least 2)")}</legend>
              {form.bundle_items.map((b, i) => (
                <div className="bundle-row" key={i}>
                  <span className="bundle-num" aria-hidden="true">
                    {i + 1}
                  </span>
                  <input
                    type="text"
                    dir="auto"
                    aria-label={t("Book {n} title", { n: i + 1 })}
                    placeholder={t("Title")}
                    value={b.title}
                    onChange={(e) => setBundleItem(i, "title", e.target.value)}
                  />
                  <input
                    type="text"
                    dir="auto"
                    aria-label={t("Book {n} author (optional)", { n: i + 1 })}
                    placeholder={t("Author (optional)")}
                    value={b.author}
                    onChange={(e) => setBundleItem(i, "author", e.target.value)}
                  />
                  <button
                    type="button"
                    className="btn btn-ghost btn-small"
                    aria-label={t("Remove book {n}", { n: i + 1 })}
                    disabled={form.bundle_items.length <= 2}
                    onClick={() => removeBundleItem(i)}
                  >
                    <Icon name="close" size={16} />
                  </button>
                </div>
              ))}
              <button type="button" className="btn btn-small" onClick={addBundleItem}>
                {t("Add another book")}
              </button>
            </fieldset>
          )}

          {!wishlist && (
            <div className="field-row">
              <div className="field">
                <label htmlFor="condition">{t("Condition")}</label>
                <select id="condition" name="condition" value={form.condition} onChange={onField}>
                  <option value="">{t("Choose…")}</option>
                  {CONDITIONS.map(([v]) => (
                    <option key={v} value={v}>
                      {conditionLabel(v)}
                    </option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label htmlFor="language">{t("Language")}</label>
                <select id="language" name="language" value={form.language} onChange={onField}>
                  <option value="">{t("Choose…")}</option>
                  {LANGUAGES.map(([v]) => (
                    <option key={v} value={v}>
                      {languageLabel(v)}
                    </option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label htmlFor="price">{t("Price (₪)")}</label>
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
            </div>
          )}

          <fieldset className="field">
            <legend>{t("Genres (choose at least one)")}</legend>
            <div className="genre-chips">
              {sortGenres(genres).map((g) => (
                <label key={g.id} className={`chip ${genreSet.has(g.id) ? "on" : ""}`}>
                  <input type="checkbox" checked={genreSet.has(g.id)} onChange={() => toggleGenre(g.id)} />
                  {genreLabel(g.name)}
                </label>
              ))}
            </div>
          </fieldset>

          {!form.is_bundle && !wishlist && (
            <div className="field">
              <label htmlFor="isbn">{t("ISBN (optional)")}</label>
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
              <label htmlFor="details">{t("Details (optional)")}</label>
              <textarea
                id="details"
                name="details"
                dir="auto"
                placeholder={
                  wishlist
                    ? t("Edition, cover, anything you're looking for")
                    : t("Edition, marks, missing pages, signed copy…")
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
              <h2>{t("Cover")}</h2>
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
            <h2>{wishlist ? t("Or upload your own cover photo") : t("Photos")}</h2>
            <span className="muted">{t("{n} of {max}", { n: photoCount, max: MAX_PHOTOS })}</span>
          </div>
          <p className="hint">
            {wishlist
              ? t("Optional, if none of the covers above fit. Max {mb} MB.", { mb: MAX_MB })
              : t("At least 1, up to {max}. Choose which photo is the cover. Max {mb} MB each.", {
                  max: MAX_PHOTOS,
                  mb: MAX_MB,
                })}
            {!wishlist && ` ${t("Press Background to put the book on white, wood, marble, linen or stone.")}`}
          </p>
          <div className="photo-grid">
            {photos.map((p, i) => (
              <div key={p.key} className="photo-item">
                <figure className="photo-tile">
                  <img src={p.url} alt={t("Photo {n}", { n: i + 1 })} />
                  {i === 0 ? (
                    <figcaption className="tag">{t("Cover")}</figcaption>
                  ) : (
                    <button
                      type="button"
                      className="photo-cover"
                      aria-label={t("Make photo {n} the cover", { n: i + 1 })}
                      onClick={() => makeCover(i)}
                      disabled={busy}
                    >
                      {t("Set as cover")}
                    </button>
                  )}
                  <button
                    type="button"
                    className="photo-tool photo-rotate"
                    aria-label={t("Rotate photo {n}", { n: i + 1 })}
                    title={t("Rotate")}
                    onClick={() => rotate(i)}
                    disabled={busy}
                  >
                    <Icon name="rotate" size={16} />
                  </button>
                  <button
                    type="button"
                    className="photo-tool photo-remove"
                    aria-label={t("Remove photo {n}", { n: i + 1 })}
                    onClick={() => removePhoto(i)}
                    disabled={busy}
                  >
                    <Icon name="close" size={16} />
                  </button>
                </figure>
                {!wishlist && (
                  <button
                    type="button"
                    className="btn btn-small photo-background"
                    aria-label={t("Change the background of photo {n}", { n: i + 1 })}
                    onClick={() => setBackgroundOf(i)}
                    disabled={busy}
                  >
                    {t("Background")}
                  </button>
                )}
              </div>
            ))}
            {photoCount < MAX_PHOTOS && (
              <label className="photo-add">
                <Icon name="plus" size={26} />
                {t("Add photos")}
                <input type="file" accept="image/*" multiple onChange={addPhotos} hidden />
              </label>
            )}
          </div>
        </section>

        <div className="form-actions">
          <Link to="/profile" className="btn btn-ghost">
            {t("Cancel")}
          </Link>
          <button type="submit" className="btn btn-primary" disabled={busy}>
            {busy ? t("Saving…") : editing ? t("Save changes") : wishlist ? t("Add to wishlist") : t("Put up for sale")}
          </button>
        </div>
      </form>

      {backgroundOf !== null && (
        <Suspense fallback={null}>
          <BackgroundPicker
            load={() => photoForBackground(backgroundOf)}
            onUse={(blob, source) => replacePhoto(backgroundOf, blob, source)}
            onClose={() => setBackgroundOf(null)}
          />
        </Suspense>
      )}

      {scannerOpen && (
        <Suspense fallback={null}>
          <IsbnScanner open={scannerOpen} onClose={() => setScannerOpen(false)} onFound={fillFromIsbn} />
        </Suspense>
      )}
    </div>
  );
}
