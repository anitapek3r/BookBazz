import hidingUrl from "../assets/mascot-hiding.webp";
import readingUrl from "../assets/mascot.webp";

/**
 * Bazz, the BookBazz mascot: the owner's drawings (design/mascot_original.jpg, design/mascot_hiding.png),
 * cut out of their backgrounds. Both poses share one frame, so they line up exactly when swapped.
 *   reading — looks out at you, holding a book (default)
 *   hiding  — hides its face behind an open book (shown while you type a password)
 * `size` is the height in px; the width follows the drawing's proportions.
 */
export const MASCOT_SRC = readingUrl;
export const MASCOT_HIDING_SRC = hidingUrl;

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
