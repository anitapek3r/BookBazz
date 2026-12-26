import Icon from "../components/Icon";
import { lazy, Suspense, useEffect, useMemo, useRef, useState } from "react";
import { Link, useLocation, useNavigate, useParams, useSearchParams } from "react-router-dom";
import api, { errorMessage, mediaUrl } from "../api/client";
import CoverPicker from "../components/CoverPicker";
import GenreTags from "../components/GenreTags";
import Modal from "../components/Modal";
import MorphSelect from "../components/MorphSelect";
import Spinner from "../components/Spinner";
import { chosenLanguages, LanguageChips, OtherLanguages, toggleLanguage } from "../components/WishLanguages";
import NotFound from "./NotFound";
import { CONDITIONS, LANGUAGES, conditionLabel, languageLabel } from "../lib/labels";
import { draftsAfter } from "../lib/drafts";
import { fillFrom } from "../lib/originFill";
import "../styles/form.css";
import { N_, translate as t, translatePlural as tn } from "../i18n";
import { rotatePhoto } from "../lib/rotatePhoto";

// The barcode library is big (~370 KB): only download it when someone opens the scanner.
const IsbnScanner = lazy(() => import("../components/IsbnScanner"));
const BackgroundPicker = lazy(() => import("../components/BackgroundPicker"));

/** Start on the photos already, so the background window opens with the book cut out. Nothing to say if it fails. */
const getBackgroundsReady = (photos) =>
  import("../background").then((background) => background.getReady(photos)).catch(() => {});

const MAX_PHOTOS = 10;
const MAX_BUNDLE_BOOKS = 50; // like the server
const MAX_DETAILS = 5000;
const MAX_MB = 5;
const DRAFTS = "/profile?library=SELL&show=DRAFT";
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

/** What a draft's form sends, saved or published. */
const draftValues = (form) => ({
  title: form.title,
  author: form.author,
  condition: form.condition,
  language: form.language,
  genres: form.genres,
  price: form.price === "" ? null : form.price,
  details: form.details,
  isbn: form.isbn,
});

function FieldProblem({ id, text }) {
  return text ? (
    <span id={`${id}-problem`} className="field-problem">
      {text}
    </span>
  ) : null;
}

/** A new form for every book: after a draft is published the next one opens at the same kind of address. */
export default function ListingForm() {
  const { id } = useParams();
  return <BookForm key={id || "new"} id={id} />;
}

/**
 * Add a book or bundle (/profile/add?library=SELL|BUY) or edit one of mine (/listings/:id/edit).
 * Library and single/bundle are chosen once, when adding (the API doesn't allow changing them later).
 * A draft (docs/spiral/turn-3.md) can be saved unfinished, published or skipped; then the next draft opens.
 */
function BookForm({ id }) {
  const editing = Boolean(id);
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const { state } = useLocation(); // drafts: { ordering } from my list, or { after, notice } from the draft before

  const [form, setForm] = useState(() => ({ ...EMPTY, library: params.get("library") === "BUY" ? "BUY" : "SELL" }));
  const [genres, setGenres] = useState([]);
  const [newPhotos, setNewPhotos] = useState([]); // [{id, original, degrees, file, url}] — adding
  const [savedPhotos, setSavedPhotos] = useState([]); // [{id, image}] — editing
  const [backgroundOf, setBackgroundOf] = useState(null); // index of the photo in the background window
  const [loading, setLoading] = useState(editing);
  const [missing, setMissing] = useState(false);
  const [error, setError] = useState("");
  const [reading, setReading] = useState(false); // "Read the cover": waiting for the AI
  const [notice, setNotice] = useState(state?.notice || "");
  const [problems, setProblems] = useState({}); // drafts: {field: what is missing}, shown at the field
  const [after, setAfter] = useState([]); // drafts: the ids of the next ones
  const [opened, setOpened] = useState(null); // drafts: the form as it was opened, to notice changes
  const [leaving, setLeaving] = useState(null); // what waits for "leave without saving?" (R36)
  const [busy, setBusy] = useState(false);
  const [scannerOpen, setScannerOpen] = useState(false);

  useEffect(() => {
    api.get("/genres/").then((res) => setGenres(res.data));
  }, []);

  useEffect(() => {
    if (!editing) return;
    api
      .get(`/listings/${id}/`)
      .then(async (res) => {
        const l = res.data;
        const loaded = {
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
        };
        setForm(loaded);
        setSavedPhotos(l.photos);
        if (l.status === "DRAFT") {
          setOpened(JSON.stringify(draftValues(loaded)));
          setAfter(state?.after ?? (await draftsAfter(id, state?.ordering).catch(() => [])));
        }
        if (l.library === "SELL") getBackgroundsReady([]);
      })
      .catch(() => setMissing(true))
      .finally(() => setLoading(false));
  }, [editing, id, state]);

  // the next draft: start at the top, for the eyes and for a screen reader
  const heading = useRef(null);
  useEffect(() => {
    if (loading || !state?.after) return;
    window.scrollTo({ top: 0 });
    heading.current?.focus({ preventScroll: true });
  }, [loading, state]);

  // free the preview URLs when leaving the page (a removed or turned photo frees its own)
  const previews = useRef(newPhotos);
  useEffect(() => {
    previews.current = newPhotos;
  }, [newPhotos]);
  useEffect(() => () => previews.current.forEach((p) => URL.revokeObjectURL(p.url)), []);

  const solved = (key) => setProblems(({ [key]: _, ...others }) => others);
  const set = (key, value) => {
    setForm((f) => ({ ...f, [key]: value }));
    solved(key);
  };
  const onField = (e) => set(e.target.name, e.target.value);
  const wishlist = form.library === "BUY";
  const draft = form.status === "DRAFT";
  const canWait = !editing && params.get("draft") === "1" && !wishlist && !form.is_bundle; // opened from my drafts
  const changed = draft && JSON.stringify(draftValues(form)) !== opened;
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
  }

  // "Read the cover": the AI reads the title, author, language and genres from a photo of the front cover. The photo
  // also becomes the listing's first photo if it has none yet.
  async function readCover(e) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setError("");
    setNotice("");
    setReading(true);
    try {
      const data = new FormData();
      data.append("image", file);
      const { data: book } = await api.post("/ai/read-cover/", data);
      setForm((f) => ({
        ...f,
        title: f.is_bundle ? book.series || book.title : book.title,
        author: book.author || f.author,
        language: book.language || f.language,
        genres: book.genre_ids.length ? book.genre_ids : f.genres,
      }));
      setProblems({});
      const addIt = (!editing || draft) && photoCount === 0 && file.size <= MAX_MB * 1024 * 1024;
      if (addIt && draft) await upload([file]);
      else if (addIt) {
        setNewPhotos((p) => [...p, newPhoto(file)]);
        getBackgroundsReady([file]);
      }
      setNotice(
        addIt
          ? t("Read from the cover: “{title}”. The photo was added too. Check what the AI filled in.", {
              title: book.title,
            })
          : t("Read from the cover: “{title}”. Check what the AI filled in.", { title: book.title }),
      );
    } catch (err) {
      setError(errorMessage(err, t("Couldn't read the cover.")));
    } finally {
      setReading(false);
    }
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
      await upload(files);
    } catch (err) {
      setError(errorMessage(err, t("Couldn't upload the photo.")));
    } finally {
      setBusy(false);
    }
  }

  async function upload(files) {
    for (const file of files) {
      const data = new FormData();
      data.append("image", file);
      const res = await api.post(`/listings/${id}/photos/`, data);
      setSavedPhotos((p) => [...p, res.data]);
      solved("photos");
    }
  }

  async function removePhoto(index) {
    if (!editing) {
      URL.revokeObjectURL(newPhotos[index].url);
      setNewPhotos((p) => p.filter((_, i) => i !== index));
      return;
    }
    if (!wishlist && !draft && savedPhotos.length <= 1)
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
  /** What is missing or wrong: {field: text}, in the order of the form. */
  function findProblems() {
    const found = {};
    if (!form.title.trim()) found.title = form.is_bundle ? t("Enter the series name.") : t("Enter the title.");
    if (!form.author.trim()) found.author = t("Enter the author.");
    if (form.is_bundle && form.bundle_items.filter((b) => b.title.trim()).length < 2)
      found.bundle_items = t("A bundle needs at least 2 books. Enter their titles.");
    if (!wishlist && !form.condition) found.condition = t("Choose the condition.");
    if (!form.language) found.language = wishlist ? t("Choose at least one language.") : t("Choose the language.");
    if (!wishlist && (form.price === "" || Number(form.price) < 0)) found.price = t("Enter a price (0 or more).");
    if (!form.genres.length) found.genres = t("Choose at least one genre.");
    if (!wishlist && photoCount < 1) found.photos = t("Add at least one photo of your copy.");
    return found;
  }

  function showError(text) {
    setError(text);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  /** The next draft, or `end` after the last one. In the browser's history it takes this draft's place. */
  function openNext(end, message) {
    if (after.length)
      navigate(`/listings/${after[0]}/edit`, { replace: true, state: { after: after.slice(1), notice: message } });
    else navigate(end, { state: { toast: message } });
  }
  const askFirst = (action) => (changed ? setLeaving(() => action) : action());

  async function publish() {
    const found = findProblems();
    const texts = Object.values(found);
    setProblems(found);
    if (texts.length) return showError(texts.length > 1 ? t("Fill in the marked fields.") : texts[0]);
    setError("");
    setBusy(true);
    try {
      await api.post(`/listings/${id}/publish/`, draftValues(form));
      openNext("/profile?library=SELL", t("“{title}” is for sale now.", { title: form.title }));
    } catch (err) {
      showError(errorMessage(err, t("Couldn't publish the book.")));
    } finally {
      setBusy(false);
    }
  }

  async function saveDraft() {
    const { title, price } = findProblems(); // the rest can wait
    const found = { ...(title && { title }), ...(price && form.price !== "" && { price }) };
    setProblems(found);
    const [problem] = Object.values(found);
    if (problem) return showError(problem);
    setError("");
    setBusy(true);
    let listingId = id;
    try {
      if (!editing) {
        const { title, author, language } = form;
        const { data } = await api.post("/listings/drafts/", { books: [{ title, author, language }] });
        listingId = data.ids[0];
        for (const { file } of newPhotos) {
          const photo = new FormData();
          photo.append("image", file);
          await api.post(`/listings/${listingId}/photos/`, photo);
        }
      }
      await api.patch(`/listings/${listingId}/`, draftValues(form));
      navigate(DRAFTS, { state: { toast: t("“{title}” was saved as a draft.", { title: form.title }) } });
    } catch (err) {
      const text = errorMessage(err, t("Couldn't save the book."));
      if (listingId === id) return showError(text);
      // the draft exists already: go on in it, so pressing again doesn't make a second one
      const notice = t("The draft was saved, but something is missing: {problem}", { problem: text });
      navigate(`/listings/${listingId}/edit`, { replace: true, state: { after: [], notice } });
    } finally {
      setBusy(false);
    }
  }

  async function submit(e) {
    e.preventDefault();
    if (draft) return publish();
    const [problem] = Object.values(findProblems());
    if (problem) return showError(problem);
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
      showError(errorMessage(err, t("Couldn't save the book.")));
    } finally {
      setBusy(false);
    }
  }

  if (missing) return <NotFound />;
  if (loading) return <Spinner />;
  if (editing && form.status && form.status !== "ACTIVE" && !draft) {
    return (
      <div className="page form-page">
        <h1>{t("This book is closed")}</h1>
        <p>
          {form.status === "SOLD"
            ? t("It's marked as sold. Reopen it from your profile to edit it.")
            : form.status === "HIDDEN"
              ? t("A moderator removed this book. You can only delete it.")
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

  const invalid = (key) => (problems[key] ? { "aria-invalid": true, "aria-describedby": `${key}-problem` } : {});

  return (
    <div className="page form-page">
      <Link to="/profile" className="back-link">
        <Icon name="back" className="arrow" /> {t("Your profile")}
      </Link>
      <h1 ref={heading} tabIndex={-1}>
        {draft
          ? t("Finish the draft")
          : editing
            ? t("Edit book")
            : wishlist
              ? t("Add a book to your wishlist")
              : t("Add a book to sell")}
      </h1>
      {draft && (
        <p className="muted">
          {t("Only you can see it until you publish it.")}{" "}
          {after.length > 0 &&
            tn("{count} more draft after this one.", "{count} more drafts after this one.", after.length)}
        </p>
      )}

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
            {!wishlist && (
              <div className="book-fill-buttons">
                <label className={`btn btn-small${reading ? " is-busy" : ""}`} aria-disabled={reading}>
                  {reading ? t("Reading the cover…") : t("Read the cover")}
                  <input type="file" accept="image/*" onChange={readCover} disabled={reading} hidden />
                </label>
                {!form.is_bundle && (
                  <button type="button" className="btn btn-small" onClick={() => setScannerOpen(true)}>
                    {t("Scan barcode")}
                  </button>
                )}
              </div>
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
                {...invalid("title")}
              />
              <FieldProblem id="title" text={problems.title} />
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
                {...invalid("author")}
              />
              <FieldProblem id="author" text={problems.author} />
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
              <button
                type="button"
                className="btn btn-small"
                onClick={addBundleItem}
                disabled={form.bundle_items.length >= MAX_BUNDLE_BOOKS}
              >
                {t("Add another book")}
              </button>
            </fieldset>
          )}

          {!wishlist && (
            <div className="field-row">
              <div className="field">
                <label htmlFor="condition">{t("Condition")}</label>
                <MorphSelect
                  id="condition"
                  value={form.condition}
                  placeholder={t("Choose…")}
                  options={CONDITIONS.map(([v]) => [v, conditionLabel(v)])}
                  onChange={(v) => set("condition", v)}
                  {...invalid("condition")}
                />
                <FieldProblem id="condition" text={problems.condition} />
              </div>
              <div className="field">
                <label htmlFor="language">{t("Language")}</label>
                <MorphSelect
                  id="language"
                  value={form.language}
                  placeholder={t("Choose…")}
                  options={LANGUAGES.map(([v]) => [v, languageLabel(v)])}
                  onChange={(v) => set("language", v)}
                  {...invalid("language")}
                />
                <FieldProblem id="language" text={problems.language} />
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
                  {...invalid("price")}
                />
                <FieldProblem id="price" text={problems.price} />
              </div>
            </div>
          )}

          <fieldset className="field">
            <legend>{t("Genres (choose at least one)")}</legend>
            <FieldProblem id="genres" text={problems.genres} />
            <GenreTags genres={genres} chosen={form.genres} onToggle={toggleGenre} />
          </fieldset>

          {!wishlist && (
            <div className="field">
              <label htmlFor="details">{t("Details (optional)")}</label>
              <textarea
                id="details"
                name="details"
                maxLength={MAX_DETAILS}
                dir="auto"
                placeholder={
                  wishlist
                    ? t("Edition, cover, anything you're looking for")
                    : t("Edition, marks, missing pages, signed copy…")
                }
                value={form.details}
                onChange={onField}
              />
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
              : t("At least one photo is needed. Press Background to change a photo's background.")}
          </p>
          <FieldProblem id="photos" text={problems.photos} />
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
          {draft ? (
            <>
              <button type="button" className="btn btn-ghost" onClick={() => askFirst(() => navigate(DRAFTS))}>
                {t("Cancel")}
              </button>
              {after.length > 0 && (
                <button type="button" className="btn" disabled={busy} onClick={() => askFirst(() => openNext(DRAFTS))}>
                  {t("Skip")}
                </button>
              )}
              <button type="button" className="btn" disabled={busy} onClick={saveDraft}>
                {t("Save draft")}
              </button>
            </>
          ) : (
            <>
              <Link to={canWait ? DRAFTS : "/profile"} className="btn btn-ghost">
                {t("Cancel")}
              </Link>
              {canWait && (
                <button type="button" className="btn" disabled={busy} onClick={saveDraft}>
                  {t("Save draft")}
                </button>
              )}
            </>
          )}
          <button
            type="submit"
            className="btn btn-primary origin-fill"
            disabled={busy}
            onPointerEnter={fillFrom}
            onPointerDown={fillFrom}
          >
            {busy
              ? t("Saving…")
              : draft
                ? t("Publish")
                : editing
                  ? t("Save changes")
                  : wishlist
                    ? t("Add to wishlist")
                    : t("Put up for sale")}
          </button>
        </div>
      </form>

      <Modal open={!!leaving} onClose={() => setLeaving(null)} title={t("Leave without saving?")}>
        <p>{t("You changed this draft and didn't save it. Your changes will be lost.")}</p>
        <div className="form-actions">
          <button type="button" className="btn btn-ghost" onClick={() => setLeaving(null)}>
            {t("Keep editing")}
          </button>
          <button type="button" className="btn btn-danger" onClick={() => leaving()}>
            {t("Leave")}
          </button>
        </div>
      </Modal>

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
