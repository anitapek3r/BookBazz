import { useEffect, useRef, useState } from "react";
import { BACKGROUNDS, findBook, putOn, setCorners } from "../background";
import { N_, translate as t } from "../i18n";
import CornerEditor from "./CornerEditor";
import Modal from "./Modal";
import Spinner from "./Spinner";

const PROBLEMS = {
  fills: N_(
    "The book fills the whole photo, so there is no background to change. If that's wrong, mark the corners of the book yourself.",
  ),
  unclear: N_("We couldn't tell the book from the background. You can mark the corners of the book yourself."),
  failed: N_("Couldn't change the background of this photo. Your photo hasn't changed."),
};
const ORIGINAL = "original";

/**
 * Window for one photo of a book for sale: the book is cut out of it, and the seller chooses what to put it on
 * (white or one of our pictures) or keeps their own photo. `load()` gives the photo as a Blob, `onUse(blob, source)`
 * saves the new one. When the cut is wrong, the seller drags the corners of the book. The work happens in this browser.
 */
export default function BackgroundPicker({ load, onUse, onClose }) {
  const [own, setOwn] = useState(""); // address of the seller's photo
  const [made, setMade] = useState({}); // background id -> { blob, url }
  const [chosen, setChosen] = useState("white");
  const [ready, setReady] = useState(false);
  const [problem, setProblem] = useState("");
  const [corners, setFound] = useState(null); // of the book in the photo, parts 0-1
  const [marking, setMarking] = useState(null); // the corners while the seller moves them
  const [saving, setSaving] = useState(false);
  const job = useRef(null); // { source, urls }

  useEffect(() => {
    let alive = true;
    const current = { source: null, urls: [] };
    job.current = current;
    (async () => {
      current.source = await load();
      if (!alive) return;
      current.urls.push(URL.createObjectURL(current.source));
      setOwn(current.urls[0]);
      const result = await findBook(current.source);
      if (!alive) return;
      setFound(result.corners);
      if (result.problem) setProblem(result.problem);
      else setReady(true);
    })().catch(() => alive && setProblem("failed"));
    return () => {
      alive = false;
      current.urls.forEach((url) => URL.revokeObjectURL(url));
    };
    // one window = one photo: the form makes a new one for the next photo
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // make the picture for the chosen background, the first time it's chosen
  const missing = ready && chosen !== ORIGINAL && !made[chosen];
  useEffect(() => {
    if (!missing) return;
    const current = job.current;
    let alive = true;
    putOn(BACKGROUNDS.find((b) => b.id === chosen)).then((result) => {
      if (!alive || job.current !== current) return;
      if (result.problem) return setProblem(result.problem);
      const url = URL.createObjectURL(result.photo);
      current.urls.push(url);
      setMade((m) => ({ ...m, [chosen]: { blob: result.photo, url } }));
    });
    return () => {
      alive = false;
    };
  }, [missing, chosen]);

  async function cutAgain() {
    const result = await setCorners(marking);
    if (result.problem) return setProblem(result.problem);
    setFound(marking);
    setMarking(null);
    setMade({});
    setProblem("");
    setReady(true);
    if (chosen === ORIGINAL) setChosen("white");
  }

  async function use() {
    if (chosen === ORIGINAL) return onClose();
    setSaving(true);
    await onUse(made[chosen].blob, job.current.source);
  }

  const shown = chosen === ORIGINAL || problem ? own : made[chosen]?.url;
  if (marking)
    return (
      <Modal open wide onClose={onClose} title={t("Mark the corners of the book")}>
        <p className="hint corner-hint">{t("Drag each circle to a corner of the book.")}</p>
        <CornerEditor photo={own} corners={marking} onChange={setMarking} />
        <div className="form-actions">
          <button type="button" className="btn" onClick={() => setMarking(null)}>
            {t("Back")}
          </button>
          <button type="button" className="btn btn-primary" onClick={cutAgain}>
            {t("Cut out the book")}
          </button>
        </div>
      </Modal>
    );
  return (
    <Modal open wide onClose={onClose} title={t("Change the background")}>
      <div className="bg-picker">
        <div className="bg-photo">
          {shown ? (
            <img src={shown} alt={t("How the photo will look")} />
          ) : (
            <Spinner label={t("Cutting out the book…")} />
          )}
        </div>
        <div className="bg-side">
          {problem ? (
            <p role="alert">{t(PROBLEMS[problem])}</p>
          ) : (
            <fieldset className="bg-choices">
              <legend>{t("Put the book on")}</legend>
              {BACKGROUNDS.map((b) => (
                <label key={b.id} className={chosen === b.id ? "on" : ""}>
                  <input
                    type="radio"
                    name="background"
                    checked={chosen === b.id}
                    onChange={() => setChosen(b.id)}
                    disabled={saving}
                  />
                  <span className="bg-swatch">{b.small && <img src={b.small} alt="" />}</span>
                  {t(b.name)}
                </label>
              ))}
              <label className={chosen === ORIGINAL ? "on" : ""}>
                <input
                  type="radio"
                  name="background"
                  checked={chosen === ORIGINAL}
                  onChange={() => setChosen(ORIGINAL)}
                  disabled={saving}
                />
                <span className="bg-swatch">{own && <img src={own} alt="" />}</span>
                {t("My own photo")}
              </label>
            </fieldset>
          )}
          {!problem && (
            <p className="hint" role="status">
              {ready
                ? t("Check that the whole book is there. Buyers should see its real condition.")
                : t("Cutting out the book can take about 10 seconds, and a little longer the first time.")}
            </p>
          )}
          {corners && (
            <button type="button" className="btn btn-small" onClick={() => setMarking(corners)} disabled={saving}>
              {problem ? t("Mark the corners") : t("Cut it wrong? Fix the corners")}
            </button>
          )}
        </div>
      </div>
      <div className="form-actions">
        <button type="button" className="btn" onClick={onClose} disabled={saving}>
          {problem ? t("Close") : t("Cancel")}
        </button>
        {!problem && (
          <button
            type="button"
            className="btn btn-primary"
            onClick={use}
            disabled={saving || (chosen !== ORIGINAL && !made[chosen])}
          >
            {saving ? t("Saving…") : t("Use this photo")}
          </button>
        )}
      </div>
    </Modal>
  );
}
