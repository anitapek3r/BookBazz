import hidingUrl from "../assets/mascot-hiding.webp";
import readingUrl from "../assets/mascot.webp";

/**
 * Bazz, the BookBazz mascot on its own (everywhere except the logo): the owner's standalone drawings.
 *   reading — looks out at you, holding a book (default: profiles, book cards without a photo, chat list)
 *   hiding  — hides its face behind an open book, with its ground shadow (empty pages)
 * The logo uses its own seated poses (see Wordmark.jsx).
 * `size` is the height in px; the width follows the drawing's proportions.
 */
export default function Mascot({ size = 96, pose = "reading", className = "", title = "" }) {
  return (
    <img
      src={pose === "hiding" ? hidingUrl : readingUrl}
      alt={title}
      aria-hidden={title ? undefined : true}
      className={`mascot ${className}`}
      style={{ height: size, width: "auto" }}
      draggable="false"
    />
  );
}
