import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import api, { errorMessage } from "../api/client";
import Icon from "../components/Icon";
import Modal from "../components/Modal";
import ShelfList from "../components/ShelfList";
import Spinner from "../components/Spinner";
import { translate as t } from "../i18n";
import { rotatePhoto } from "../lib/rotatePhoto";
import "../styles/shelf.css";

const MAX_MB = 10;
const SMALL = 1200; // R13: under this many pixels on the longer side, small spines are often misread

/**
 * Photo of a shelf (/profile/shelf, docs/spiral/turn-1.md): the seller chooses a photo, turns it until the titles lie
 * flat (sideways Hebrew is hardly read at all), and the AI lists the books it can read. The seller corrects the list and
 * saves it as private drafts (components/ShelfList.jsx, turn-2.md). The photo is never saved.
 */
export default function ShelfReader() {
  const [original, setOriginal] = useState(null); // the file as it was chosen: every turn starts from it
  const [photo, setPhoto] = useState(null); // {file, url}: as it is shown, and as it is sent
  const [small, setSmall] = useState(false);
  const [turning, setTurning] = useState(false);
  const [books, setBooks] = useState(null);
  const [changed, setChanged] = useState(false); // the seller corrected the list
  const [replace, setReplace] = useState(null); // what waits for "replace the list?" (R24)
  const [reading, setReading] = useState(false);
  const [error, setError] = useState("");
  const degrees = useRef(0);

  const url = photo?.url;
  useEffect(() => () => url && URL.revokeObjectURL(url), [url]); // frees the last picture when another is shown

  /** Do it now, or ask first if it would throw away corrections. */
  const askFirst = (action) => (changed ? setReplace(() => action) : action());

  function show(file) {
    setPhoto(file && { file, url: URL.createObjectURL(file) });
    clearList();
  }

  function clearList() {
    setBooks(null);
    setChanged(false);
    setError("");
  }

  function onFile(e) {
    const file = e.target.files?.[0];
    e.target.value = ""; // so the same photo can be chosen again
    if (file) askFirst(() => choose(file));
  }

  function choose(file) {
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
    clearList();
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
                <button
                  type="button"
                  className="btn btn-small"
                  onClick={() => askFirst(() => turn(-90))}
                  disabled={reading}
                >
                  <Icon name="rotate" className="turn-left" /> {t("Turn left")}
                </button>
                <button
                  type="button"
                  className="btn btn-small"
                  onClick={() => askFirst(() => turn(90))}
                  disabled={reading}
                >
                  <Icon name="rotate" /> {t("Turn right")}
                </button>
              </div>
              {small && (
                <p className="form-notice" role="status">
                  {t("This photo is small, so the list may have more mistakes. A photo taken closer works better.")}
                </p>
              )}
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => askFirst(read)}
                disabled={reading || turning}
              >
                {t("Read the shelf")}
              </button>
            </>
          )}
          <label className={`btn ${photo ? "" : "btn-primary"} ${reading ? "disabled" : ""}`}>
            <Icon name="camera" />
            {photo ? t("Try another photo") : t("Choose a photo")}
            <input type="file" accept="image/*" onChange={onFile} disabled={reading} className="visually-hidden" />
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

        {books && <ShelfList books={books} onChanged={() => setChanged(true)} />}
      </div>

      <Modal open={!!replace} onClose={() => setReplace(null)} title={t("Replace the list?")}>
        <p>{t("You changed the list and didn't save it. Your changes will be lost.")}</p>
        <div className="form-actions">
          <button type="button" className="btn btn-ghost" onClick={() => setReplace(null)}>
            {t("Keep the list")}
          </button>
          <button
            type="button"
            className="btn btn-danger"
            onClick={() => {
              setReplace(null);
              replace();
            }}
          >
            {t("Replace")}
          </button>
        </div>
      </Modal>
    </div>
  );
}
