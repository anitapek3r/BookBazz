import { useEffect, useRef } from "react";

/** How far a section has come in: 0 = its top is at the bottom of the screen, 1 = its middle is at the top. */
export const progress = ({ top, height }, screen) => Math.min(1, Math.max(0, (screen - top) / (screen + height / 2)));

/**
 * Keeps --p (0 to 1, see progress) on every [data-reveal] inside the returned ref while the page scrolls; the CSS
 * decides what moves with it. With "reduced motion" nothing is set, and the CSS shows everything in its place.
 */
export function useScrollReveal() {
  const ref = useRef(null);
  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return undefined;
    const sections = [...ref.current.querySelectorAll("[data-reveal]")];
    let waiting = 0;
    const update = () => {
      waiting = 0;
      const places = sections.map((el) => progress(el.getBoundingClientRect(), window.innerHeight)); // read all, then write
      sections.forEach((el, i) => el.style.setProperty("--p", places[i].toFixed(4)));
    };
    const later = () => (waiting ||= requestAnimationFrame(update));
    update();
    window.addEventListener("scroll", later, { passive: true });
    window.addEventListener("resize", later);
    return () => {
      cancelAnimationFrame(waiting);
      window.removeEventListener("scroll", later);
      window.removeEventListener("resize", later);
    };
  }, []);
  return ref;
}
