import { useEffect, useRef } from "react";
import "../styles/bookshelf.css";

// The spines on the shelf: [width, height, colour, band colour, leaning?]. Sizes in em, so the shelf scales.
const GOLD = "#eeb044";
const RUST = "#b9532f";
const CREAM = "#f3e6c8";
const SAGE = "#3f7f6b";
const ORANGE = "#e08a3c";
const MOSS = "#2c6453";
const SPINES = [
  [2.6, 9.6, RUST, CREAM],
  [1.7, 8.2, CREAM, RUST],
  [2.2, 10.6, SAGE, GOLD],
  [1.5, 8.8, GOLD, MOSS],
  [3, 9.2, MOSS, CREAM],
  [1.8, 10.2, ORANGE, CREAM],
  [2.1, 8.6, CREAM, SAGE, true],
  [2.4, 10.9, GOLD, RUST],
  [1.6, 9, SAGE, CREAM],
  [2.8, 9.9, RUST, GOLD],
  [1.9, 8.3, MOSS, GOLD],
];
const COUNT = 48; // enough for the widest screens; what doesn't fit is cut off
const REACH = 110; // px around the cursor in which books rise

/** Decorative shelf of books for the login page. Books near the mouse slide up a little, like a hand passing over them. */
export default function Bookshelf() {
  const shelf = useRef(null);

  useEffect(() => {
    const still = window.matchMedia("(prefers-reduced-motion: reduce)");
    const books = [...shelf.current.children];
    let frame = 0;
    let x = null;

    function lift() {
      frame = 0;
      for (const book of books) {
        const middle = book.offsetLeft + book.offsetWidth / 2 + shelf.current.getBoundingClientRect().left;
        const near = x === null ? 0 : Math.max(0, 1 - Math.abs(middle - x) / REACH);
        book.style.setProperty("--lift", near.toFixed(3));
      }
    }
    function onMove(event) {
      if (event.pointerType !== "mouse" || still.matches) return;
      const box = shelf.current.getBoundingClientRect();
      const over = event.clientY >= box.top && event.clientX >= box.left && event.clientX <= box.right;
      const next = over ? event.clientX : null;
      if (next === x) return;
      x = next;
      frame ||= requestAnimationFrame(lift);
    }
    window.addEventListener("pointermove", onMove);
    return () => {
      window.removeEventListener("pointermove", onMove);
      cancelAnimationFrame(frame);
    };
  }, []);

  return (
    <div className="bookshelf" aria-hidden="true">
      <div className="bookshelf-row" ref={shelf}>
        {Array.from({ length: COUNT }, (_, i) => {
          const [width, height, colour, band, lean] = SPINES[i % SPINES.length];
          return (
            <span
              key={i}
              className={`spine ${lean ? "spine-leaning" : ""}`}
              style={{
                width: `${width}em`,
                "--tall": `${height + ((i * 7) % 5) * 0.15}em`, // small differences, so the row doesn't look copied
                "--colour": colour,
                "--band": band,
                "--i": i,
              }}
            />
          );
        })}
      </div>
    </div>
  );
}
