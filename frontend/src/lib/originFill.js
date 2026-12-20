/**
 * Buttons that fill with a circle that grows from where the mouse came in (CSS: `.origin-fill` in global.css).
 * Give a button `className="origin-fill"` and `onPointerEnter={fillFrom}` / `onPointerDown={fillFrom}`.
 * Without a pointer (keyboard focus) the circle grows from the middle.
 */
export function fillFrom(event) {
  const button = event.currentTarget;
  const box = button.getBoundingClientRect();
  const x = event.clientX - box.left;
  const y = event.clientY - box.top;
  // big enough to reach the farthest corner
  const far = Math.max(
    Math.hypot(x, y),
    Math.hypot(box.width - x, y),
    Math.hypot(x, box.height - y),
    Math.hypot(box.width - x, box.height - y),
  );
  button.style.setProperty("--fill-x", `${x}px`);
  button.style.setProperty("--fill-y", `${y}px`);
  button.style.setProperty("--fill-size", `${Math.ceil(2 * far)}px`);
}
