import { useRef, useState } from "react";
import { translate as t } from "../i18n";

const STEP = 0.005; // one press of an arrow key, as a part of the photo
const KEYS = { ArrowLeft: [-STEP, 0], ArrowRight: [STEP, 0], ArrowUp: [0, -STEP], ArrowDown: [0, STEP] };
const limit = (value) => Math.min(1, Math.max(0, value));

/** The seller's photo with the book's four corners on it, to drag (or move with the arrow keys) to the right places. */
export default function CornerEditor({ photo, corners, onChange }) {
  const area = useRef(null);
  const [held, setHeld] = useState(null); // index of the corner being dragged

  const move = (index, x, y) => onChange(corners.map((c, i) => (i === index ? [limit(x), limit(y)] : c)));

  function drag(event, index) {
    const box = area.current.getBoundingClientRect();
    move(index, (event.clientX - box.left) / box.width, (event.clientY - box.top) / box.height);
  }

  return (
    <div className="corner-editor" ref={area} dir="ltr">
      <img src={photo} alt={t("Your photo")} draggable={false} />
      <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
        <path d={`M0 0H100V100H0Z M${corners.map(([x, y]) => `${x * 100} ${y * 100}`).join("L")}Z`} />
        <polygon points={corners.map(([x, y]) => `${x * 100},${y * 100}`).join(" ")} />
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
  );
}
