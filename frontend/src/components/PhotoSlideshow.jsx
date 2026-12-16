import { useRef } from "react";
import { mediaUrl } from "../api/client";

function Chevron({ direction }) {
  return (
    <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
      <path
        d={direction === "left" ? "M15 5 8 12l7 7" : "M9 5l7 7-7 7"}
        fill="none"
        stroke="currentColor"
        strokeWidth="3"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

/**
 * A listing's photos as a slideshow: one big photo, small ‹ › arrows on its sides, a "2 / 5" counter and the
 * thumbnails below. Also works with the keyboard (← → while the photo has focus) and by swiping on a phone.
 * The arrows go round: Next on the last photo shows the first again.
 * Controlled: the page keeps `index` (so it can reset it when another listing opens).
 */
export default function PhotoSlideshow({ photos, index, onChange, title }) {
  const swipeStart = useRef(null);
  const count = photos.length;
  const go = (step) => onChange((index + step + count) % count);
  const many = count > 1;

  function onKeyDown(e) {
    if (!many) return;
    if (e.key === "ArrowLeft") {
      e.preventDefault();
      go(-1);
    } else if (e.key === "ArrowRight") {
      e.preventDefault();
      go(1);
    }
  }

  function onPointerDown(e) {
    if (e.pointerType !== "mouse") swipeStart.current = e.clientX;
  }

  function onPointerUp(e) {
    if (swipeStart.current === null) return;
    const dx = e.clientX - swipeStart.current;
    swipeStart.current = null;
    if (many && Math.abs(dx) > 40) go(dx < 0 ? 1 : -1);
  }

  return (
    <>
      <div
        className="listing-photo slideshow"
        role="region"
        aria-roledescription="slideshow"
        aria-label={`Photos of ${title}`}
        tabIndex={many ? 0 : undefined}
        onKeyDown={onKeyDown}
        onPointerDown={onPointerDown}
        onPointerUp={onPointerUp}
        onPointerCancel={() => (swipeStart.current = null)}
      >
        <img src={mediaUrl(photos[index].image)} alt={`Photo ${index + 1} of ${count}: ${title}`} draggable="false" />
        {many && (
          <>
            <button type="button" className="slide-arrow slide-prev" onClick={() => go(-1)} aria-label="Previous photo">
              <Chevron direction="left" />
            </button>
            <button type="button" className="slide-arrow slide-next" onClick={() => go(1)} aria-label="Next photo">
              <Chevron direction="right" />
            </button>
            <span className="slide-count" aria-live="polite">
              {index + 1} / {count}
            </span>
          </>
        )}
      </div>
      {many && (
        <div className="listing-thumbs" role="group" aria-label="Choose a photo">
          {photos.map((p, i) => (
            <button
              key={p.id}
              type="button"
              className={i === index ? "active" : ""}
              aria-label={`Show photo ${i + 1}`}
              aria-pressed={i === index}
              onClick={() => onChange(i)}
            >
              <img src={mediaUrl(p.image)} alt="" />
            </button>
          ))}
        </div>
      )}
    </>
  );
}
