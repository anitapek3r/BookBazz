import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import api, { errorMessage } from "../api/client";
import Icon from "../components/Icon";
import Spinner from "../components/Spinner";
import { translate as t, translatePlural as tn } from "../i18n";
import { languageLabel } from "../lib/labels";
import { rotatePhoto } from "../lib/rotatePhoto";
import "../styles/shelf.css";

const MAX_MB = 10;
const SMALL = 1200; // R13: under this many pixels on the longer side, small spines are often misread

/**
 * Photo of a shelf (/profile/shelf, docs/spiral/turn-1.md): the seller chooses a photo, turns it until the titles lie
 * flat (sideways Hebrew is hardly read at all), and the AI lists the books it can read. Turn 1 only shows the list;
 * nothing is saved, not the photo and not the books.
 */
export default function ShelfReader() {
  const [original, setOriginal] = useState(null); // the file as it was chosen: every turn starts from it
  const [photo, setPhoto] = useState(null); // {file, url}: as it is shown, and as it is sent
  const [small, setSmall] = useState(false);
  const [turning, setTurning] = useState(false);
  const [books, setBooks] = useState(null);
  const [reading, setReading] = useState(false);
  const [error, setError] = useState("");
  const degrees = useRef(0);
  const result = useRef(null);

  const url = photo?.url;
  useEffect(() => () => url && URL.revokeObjectURL(url), [url]); // frees the last picture when another is shown

  useEffect(() => {
    if (books) result.current?.focus(); // on a phone the list is below the photo; also read out by screen readers
  }, [books]);

  function show(file) {
    setPhoto(file && { file, url: URL.createObjectURL(file) });
    setBooks(null);
    setError("");
  }

  function choose(e) {
    const file = e.target.files?.[0];
    e.target.value = ""; // so the same photo can be chosen again
    if (!file) return;
    const tooBig = file.size > MAX_MB * 1024 * 1024;
    degrees.current = 0;
    setSmall(false);
    setOriginal(tooBig ? null : file);
    show(tooBig ? null : file);
    if (tooBig) setError(t("“{name}” is bigger than {mb} MB.", { name: file.name, mb: MAX_MB }));
  }

  async function turn(by) {
    const wanted = (degrees.current + by + 360) % 360;
    degrees.current = wanted;
    setTurning(true); // no reading until the turned photo is the one on the page
    try {
      const file = await rotatePhoto(original, wanted);
      if (degrees.current !== wanted) return; // pressed again meanwhile: that turn finishes the job
      show(file);
    } catch {
      degrees.current = 0;
      show(original);
      setError(t("Couldn't turn the photo."));
    }
    setTurning(false);
  }

  async function read() {
    setBooks(null);
    setError("");
    setReading(true);
    try {
      const data = new FormData();
      data.append("image", photo.file);
      const res = await api.post("/ai/read-shelf/", data);
      setBooks(res.data.books);
    } catch (err) {
      setError(errorMessage(err, t("Couldn't read the shelf.")));
    } finally {
      setReading(false);
    }
  }

  return (
    <div className="page shelf-page">
      <Link to="/profile" className="back-link">
        <Icon name="back" className="arrow" /> {t("Your profile")}
      </Link>
      <h1>{t("Photo of a shelf")}</h1>
      <p className="shelf-intro">
        {t("Take one photo of your books, and the AI lists the titles and authors it can read on the spines.")}
      </p>

      {error && (
        <div className="form-error" role="alert">
          <p>{error}</p>
          <Link to="/profile/add?library=SELL">{t("Add a book by hand")}</Link>
        </div>
      )}

      <div className="shelf-columns">
        <div className="shelf-photo">
          {photo && (
            <>
              <img
                src={photo.url}
                alt={t("The photo you chose")}
                onLoad={(e) => setSmall(Math.max(e.target.naturalWidth, e.target.naturalHeight) < SMALL)}
              />
              <p>{t("Turn the photo until the titles lie flat. Titles on their side are often misread.")}</p>
              <div className="shelf-turn" dir="ltr">
                <button type="button" className="btn btn-small" onClick={() => turn(-90)} disabled={reading}>
                  <Icon name="rotate" className="turn-left" /> {t("Turn left")}
                </button>
                <button type="button" className="btn btn-small" onClick={() => turn(90)} disabled={reading}>
                  <Icon name="rotate" /> {t("Turn right")}
                </button>
              </div>
              {small && (
                <p className="form-notice" role="status">
                  {t("This photo is small, so the list may have more mistakes. A photo taken closer works better.")}
                </p>
              )}
              <button type="button" className="btn btn-primary" onClick={read} disabled={reading || turning}>
                {t("Read the shelf")}
              </button>
            </>
          )}
          <label className={`btn ${photo ? "" : "btn-primary"} ${reading ? "disabled" : ""}`}>
            <Icon name="camera" />
            {photo ? t("Try another photo") : t("Choose a photo")}
            <input type="file" accept="image/*" onChange={choose} disabled={reading} className="visually-hidden" />
          </label>
          <p className="muted">
            {t("The photo is sent to an AI service to be read. BookBazz doesn't save it.")}{" "}
            {!photo && t("A sharp photo of one shelf, taken from close up, works best.")}
          </p>
        </div>

        {reading && (
          <div className="shelf-reading">
            <Spinner label={t("Reading the shelf…")} />
            <p aria-hidden="true">{t("Reading the shelf…")}</p>
          </div>
        )}

        {books && (
          <section className="shelf-result">
            <h2 ref={result} tabIndex={-1}>
              {tn("{count} book found", "{count} books found", books.length)}
            </h2>
            <p className="muted">
              {t("The AI can make mistakes, and some books may be missing. Nothing was added to your library yet.")}
            </p>
            <ol>
              {books.map((book) => (
                <li key={`${book.title}|${book.author}`}>
                  <span className="shelf-title">
                    <bdi>{book.title}</bdi>
                  </span>
                  <span className="muted">
                    <bdi>{book.author || t("Author not read")}</bdi>
                    {book.language && ` · ${languageLabel(book.language)}`}
                  </span>
                </li>
              ))}
            </ol>
          </section>
        )}
      </div>
    </div>
  );
}
