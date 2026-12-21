import { useCallback, useEffect, useLayoutEffect, useRef } from "react";

/**
 * Tabs whose underline is a row of 40 small gold squares. On a new tab they stream over one after another, each on a
 * little spring, and the fast ones glow green for a moment. Drawn on a canvas, only while something moves.
 * tabs: [{ value, label, count? }]; value = the chosen one; onChange(value). Arrow keys move between tabs.
 */
const DOTS = 40;
const DOT = 2.4; // size of one square in CSS pixels
const GOLD = [238, 176, 68]; // --gold
const GREEN = [35, 89, 74]; // --green-mid

const reducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const mix = (a, b, k) => a.map((v, i) => Math.round(v + (b[i] - v) * k));

export default function PixelTabs({ tabs, value, onChange, label, className = "" }) {
  const listRef = useRef(null);
  const tabRefs = useRef([]);
  const canvasRef = useRef(null);
  const dots = useRef([]);
  const frame = useRef(0);
  const lastTime = useRef(0);
  const shown = useRef(-1);
  const index = Math.max(
    0,
    tabs.findIndex((tab) => tab.value === value),
  );
  const indexRef = useRef(index);

  /** Left and right end of the line under tab i, in canvas pixels (CSS px). */
  const span = (i) => {
    const tab = tabRefs.current[i];
    const list = listRef.current;
    if (!tab || !list) return [0, 0];
    const a = tab.getBoundingClientRect();
    const b = list.getBoundingClientRect();
    return [a.left - b.left, a.right - b.left];
  };

  const draw = useCallback(function step(now) {
    frame.current = 0;
    const canvas = canvasRef.current;
    const list = listRef.current;
    if (!canvas || !list) return;
    const ratio = window.devicePixelRatio || 1;
    const width = list.clientWidth;
    const height = canvas.clientHeight;
    if (canvas.width !== Math.round(width * ratio)) {
      canvas.width = Math.round(width * ratio);
      canvas.height = Math.round(height * ratio);
    }
    const ctx = canvas.getContext("2d");
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    ctx.clearRect(0, 0, width, height);

    const [a, b] = span(indexRef.current);
    const target = (k) => a + ((b - a - DOT) * k) / (DOTS - 1);
    if (dots.current.length !== DOTS) {
      dots.current = Array.from({ length: DOTS }, (_, k) => ({ x: target(k), v: 0, start: 0 }));
    }
    const dt = Math.min(0.032, (now - (lastTime.current || now)) / 1000) || 0.016;
    lastTime.current = now;
    const still = reducedMotion();
    const seconds = now / 1000;
    let moving = false;
    dots.current.forEach((dot, k) => {
      const goal = target(k);
      if (still) {
        dot.x = goal;
        dot.v = 0;
      } else if (seconds >= dot.start) {
        // a damped spring: stiffness 240, damping ratio 0.7
        const force = -240 * (dot.x - goal) - 2 * 0.7 * Math.sqrt(240) * dot.v;
        dot.v += force * dt;
        dot.x += dot.v * dt;
      }
      if (Math.abs(goal - dot.x) > 0.3 || Math.abs(dot.v) > 5) moving = true;
      const speed = Math.min(1, Math.abs(dot.v) / 500);
      const [r, g, bl] = mix(GOLD, GREEN, speed);
      ctx.fillStyle = `rgb(${r} ${g} ${bl})`;
      ctx.globalAlpha = 1;
      ctx.fillRect(dot.x, 0, DOT, DOT);
      ctx.globalAlpha = 0.6 + speed * 0.4;
      ctx.fillRect(dot.x, DOT + 0.8, DOT, DOT);
    });
    if (moving) frame.current = requestAnimationFrame(step);
    else lastTime.current = 0;
  }, []);

  const redraw = useCallback(() => {
    if (!frame.current) frame.current = requestAnimationFrame(draw);
  }, [draw]);

  useLayoutEffect(() => {
    indexRef.current = index;
    const before = shown.current;
    shown.current = index;
    if (before === -1 || before === index) {
      dots.current = []; // first draw: the line simply sits under the tab
    } else {
      // the squares leave one after another, starting with the ones nearest the new tab
      const now = performance.now() / 1000;
      const [a] = span(index);
      const [b] = span(before);
      const forward = a > b;
      dots.current.forEach((dot, k) => {
        dot.start = now + ((forward ? DOTS - 1 - k : k) / (DOTS - 1)) * 0.14;
      });
    }
    redraw();
  }, [index, redraw]);

  useEffect(() => {
    // a new size or a new count changes where the tab is: put the line under it again
    const list = listRef.current;
    const seen = new ResizeObserver(() => {
      dots.current = [];
      redraw();
    });
    seen.observe(list);
    document.fonts?.ready.then(() => {
      dots.current = [];
      redraw();
    });
    return () => {
      seen.disconnect();
      cancelAnimationFrame(frame.current);
      frame.current = 0;
    };
  }, [redraw]);

  const onKeyDown = (event) => {
    const n = tabs.length;
    const rtl = getComputedStyle(event.currentTarget).direction === "rtl";
    const step = { ArrowRight: rtl ? -1 : 1, ArrowLeft: rtl ? 1 : -1 }[event.key];
    let next;
    if (step) next = (index + step + n) % n;
    else if (event.key === "Home") next = 0;
    else if (event.key === "End") next = n - 1;
    else return;
    event.preventDefault();
    onChange(tabs[next].value);
    tabRefs.current[next]?.focus();
  };

  return (
    <div className={`pixel-tabs ${className}`}>
      <div ref={listRef} className="library-tabs" role="tablist" aria-label={label}>
        {tabs.map((tab, i) => (
          <button
            key={tab.value}
            ref={(node) => {
              tabRefs.current[i] = node;
            }}
            type="button"
            role="tab"
            aria-selected={i === index}
            tabIndex={i === index ? 0 : -1}
            onClick={() => onChange(tab.value)}
            onKeyDown={onKeyDown}
          >
            {tab.label}
            {tab.count !== undefined && tab.count !== null && <span className="count">{tab.count}</span>}
          </button>
        ))}
      </div>
      <canvas ref={canvasRef} className="pixel-tabs-line" aria-hidden="true" />
    </div>
  );
}
