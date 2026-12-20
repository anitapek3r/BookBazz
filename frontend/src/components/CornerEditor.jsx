import { useRef, useState } from "react";
import { translate as t } from "../i18n";

const STEP = 0.005; // one press of an arrow key, as a part of the photo
const KEYS = { ArrowLeft: [-STEP, 0], ArrowRight: [STEP, 0], ArrowUp: [0, -STEP], ArrowDown: [0, STEP] };
const MOST = 12;
// where a book the seller adds starts, in the middle of the photo
const NEW_BOOK = [
  [0.35, 0.3],
  [0.65, 0.3],
  [0.65, 0.7],
  [0.35, 0.7],
];
const limit = (value) => Math.min(1, Math.max(0, value));

/**
 * The seller's photo with the corners of the books on it, to drag (or move with the arrow keys) to the right places.
 * books: for each book four [x, y], as parts (0-1) of the photo. Only the chosen book shows its circles.
 */
export default function CornerEditor({ photo, books, onChange }) {
  const area = useRef(null);
  const [chosen, setChosen] = useState(0);
  const [held, setHeld] = useState(null); // index of the corner being dragged
  const corners = books[chosen];

  const move = (index, x, y) =>
    onChange(books.map((b, n) => (n === chosen ? b.map((c, i) => (i === index ? [limit(x), limit(y)] : c)) : b)));

  function drag(event, index) {
    const box = area.current.getBoundingClientRect();
    move(index, (event.clientX - box.left) / box.width, (event.clientY - box.top) / box.height);
  }

  function add() {
    onChange([...books, NEW_BOOK]);
    setChosen(books.length);
  }

  function remove() {
    onChange(books.filter((_, n) => n !== chosen));
    setChosen(0);
  }

  const points = (book) => book.map(([x, y]) => `${x * 100},${y * 100}`).join(" ");
  return (
    <>
      <p className="hint corner-hint">
        {books.length > 1
          ? t("Drag each circle to a corner of the book. Press another book to move its corners.")
          : t("Drag each circle to a corner of the book.")}
      </p>
      <div className="corner-editor" ref={area} dir="ltr">
        <img src={photo} alt={t("Your photo")} draggable={false} />
        <svg viewBox="0 0 100 100" preserveAspectRatio="none">
          <mask id="outside-books">
            <rect width="100" height="100" fill="#fff" />
            {books.map((book, n) => (
              <polygon key={n} points={points(book)} className="hole" />
            ))}
          </mask>
          <rect className="dim" width="100" height="100" mask="url(#outside-books)" />
          {books.map((book, n) =>
            n === chosen ? null : (
              <polygon
                key={n}
                className="other"
                points={points(book)}
                role="button"
                tabIndex={0}
                aria-label={t("Choose book {n}", { n: n + 1 })}
                onClick={() => setChosen(n)}
                onKeyDown={(e) => {
                  if (e.key !== "Enter" && e.key !== " ") return;
                  e.preventDefault();
                  setChosen(n);
                }}
              />
            ),
          )}
          <polygon points={points(corners)} className="chosen" />
        </svg>
        {corners.map(([x, y], i) => (
          <button
            key={i}
            type="button"
            className={held === i ? "corner held" : "corner"}
            style={{ left: `${x * 100}%`, top: `${y * 100}%` }}
            aria-label={t("Corner {n} of the book: drag it or use the arrow keys", { n: i + 1 })}
            onPointerDown={(e) => {
              e.currentTarget.setPointerCapture(e.pointerId);
              setHeld(i);
            }}
            onPointerMove={(e) => held === i && drag(e, i)}
            onPointerUp={() => setHeld(null)}
            onPointerCancel={() => setHeld(null)}
            onKeyDown={(e) => {
              if (!KEYS[e.key]) return;
              e.preventDefault();
              move(i, x + KEYS[e.key][0], y + KEYS[e.key][1]);
            }}
          />
        ))}
      </div>
      <div className="corner-books">
        <button type="button" className="btn btn-small" onClick={add} disabled={books.length >= MOST}>
          {t("Add another book")}
        </button>
        {books.length > 1 && (
          <button type="button" className="btn btn-small" onClick={remove}>
            {t("Remove this book")}
          </button>
        )}
      </div>
    </>
  );
}
