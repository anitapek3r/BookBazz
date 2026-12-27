import { N_, translate as t } from "../i18n";
import "./cover.css";

// Old classics with covers drawn here: no publisher's cover is shown.
export const BOOKS = {
  pride: [
    N_("Pride and Prejudice"),
    "Jane Austen",
    35,
    "#23594a",
    "#eeb044",
    "M4 11h40L24 27zM4 17v24h40V17L24 33z", // a letter, like the one Darcy writes
  ],
  dracula: [N_("Dracula"), "Bram Stoker", 30, "#8c2f23", "#fbecc9", "M31 6a21 21 0 1 0 12 32A18 18 0 0 1 31 6z"],
  emma: [N_("Emma"), "Jane Austen", 25, "#eeb044", "#14382f", "M24 42C-6 24 8 4 24 16 40 4 54 24 24 42z"],
  alice: [N_("Alice in Wonderland"), "Lewis Carroll", 28, "#2f6f8f", "#fdfcf9", "M24 4l17 22-17 22L7 26z"],
  moby: [N_("Moby-Dick"), "Herman Melville", 40, "#14382f", "#bfd3c9", "M4 30q10-14 20 0t20 0v6q-10 14-20 0t-20 0z"],
  women: [
    N_("Little Women"),
    "Louisa May Alcott",
    32,
    "#fce3c2",
    "#b3541e",
    "M8 10h6v36H8zm9 6h6v30h-6zm9-4h6v34h-6zm9 8h6v26h-6z",
  ],
};

/** A drawn book cover. `a` = its name in the film's script (timeline.js). */
export default function Cover({ book, a, className = "" }) {
  const [title, author, , paper, ink, shape] = BOOKS[book];
  return (
    <span className={`film-cover ${className}`} data-a={a} style={{ background: paper, color: ink }}>
      <b>{t(title)}</b>
      <svg viewBox="0 0 48 52">
        <path d={shape} fill="currentColor" />
      </svg>
      <i dir="ltr">{author}</i>
    </span>
  );
}
