import { useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { useT } from "../i18n";
import Icon from "./Icon";

const CLOSING_MS = 160; // the list folds back into the button
const EDGE = 8; // px kept free at the sides of the screen
const screenWidth = () => document.documentElement.clientWidth; // without the scrollbar, unlike innerWidth

/**
 * A dropdown whose button grows into its list of choices (and folds back when closed), in the site's colours.
 * Used instead of <select>. options: [[value, label]]; onChange gets the chosen value.
 * icon: the button shows only this icon instead of the chosen value (then label must say what is chosen).
 * id: for a <label htmlFor>; label: its name when there is no visible label. Keyboard: like a real <select>
 * (arrows, Home/End, Enter/Space, Escape, a letter jumps to the next choice starting with it).
 */
export default function MorphSelect({
  id,
  value,
  options,
  onChange,
  placeholder,
  label,
  icon,
  className = "",
  ...aria
}) {
  const { lang } = useT();
  const listId = useId();
  const button = useRef(null);
  const panel = useRef(null);
  const folding = useRef(null); // the timer that ends the closing
  const [open, setOpen] = useState(false);
  const [closing, setClosing] = useState(false);
  const [active, setActive] = useState(0); // the choice the keyboard is on
  const [place, setPlace] = useState(null); // where the list opens: { style, up }

  const index = options.findIndex(([v]) => String(v) === String(value));
  const shown = index >= 0 ? options[index][1] : placeholder;
  const face = icon ? (
    <Icon name={icon} size={20} />
  ) : (
    <>
      <span className="morph-value">{shown}</span>
      <Icon name="chevron" size={16} />
    </>
  );

  function openList() {
    const box = button.current.getBoundingClientRect();
    const below = innerHeight - box.bottom;
    const up = below < Math.min(18 * 16, options.length * 44 + 60) && box.top > below;
    const rtl = document.documentElement.dir === "rtl";
    const style = {
      minWidth: box.width,
      [up ? "bottom" : "top"]: up ? innerHeight - box.bottom : box.top,
      [rtl ? "right" : "left"]: rtl ? screenWidth() - box.right : box.left,
      "--from": `${box.height}px`,
    };
    clearTimeout(folding.current); // pressed again while it was still closing
    setPlace({ style, up });
    setActive(Math.max(0, index));
    setClosing(false);
    setOpen(true);
  }

  function close({ focus = true } = {}) {
    if (!open || closing) return;
    setClosing(true);
    folding.current = setTimeout(() => {
      setOpen(false);
      setClosing(false);
    }, CLOSING_MS);
    if (focus) button.current?.focus();
  }

  function choose(i) {
    if (String(options[i][0]) !== String(value)) onChange(options[i][0]);
    close();
  }

  useEffect(() => () => clearTimeout(folding.current), []);

  // a list wider than the space left: move it back inside the screen
  useLayoutEffect(() => {
    if (!open || !panel.current) return;
    const box = panel.current.getBoundingClientRect();
    const width = screenWidth();
    const shift = box.right > width - EDGE ? width - EDGE - box.right : box.left < EDGE ? EDGE - box.left : 0;
    panel.current.style.setProperty("--shift", `${shift}px`);
    panel.current.querySelector('[aria-selected="true"]')?.scrollIntoView({ block: "nearest" });
  }, [open]);

  // close on a click outside, when the page scrolls or the window changes size
  useEffect(() => {
    if (!open || closing) return;
    const outside = (e) => !panel.current?.contains(e.target) && !button.current?.contains(e.target) && close();
    const moved = (e) => !(e.target instanceof Node && panel.current?.contains(e.target)) && close({ focus: false });
    document.addEventListener("pointerdown", outside);
    addEventListener("scroll", moved, true);
    addEventListener("resize", moved);
    return () => {
      document.removeEventListener("pointerdown", outside);
      removeEventListener("scroll", moved, true);
      removeEventListener("resize", moved);
    };
  });

  useEffect(() => {
    if (open) panel.current?.querySelector(`[data-index="${active}"]`)?.scrollIntoView({ block: "nearest" });
  }, [open, active]);

  function onKeyDown(e) {
    const last = options.length - 1;
    const keys = {
      ArrowDown: () => (open ? setActive((a) => Math.min(last, a + 1)) : openList()),
      ArrowUp: () => (open ? setActive((a) => Math.max(0, a - 1)) : openList()),
      Home: () => open && setActive(0),
      End: () => open && setActive(last),
      Enter: () => (open ? choose(active) : openList()),
      " ": () => (open ? choose(active) : openList()),
      Escape: () => close(),
      Tab: () => open && close({ focus: false }),
    };
    if (keys[e.key]) {
      if (e.key !== "Tab" && (open || e.key !== "Escape")) e.preventDefault();
      return keys[e.key]();
    }
    if (open && e.key.length === 1) {
      // a letter: the next choice that starts with it
      const letter = e.key.toLocaleLowerCase(lang);
      for (let step = 1; step <= options.length; step++) {
        const i = (active + step) % options.length;
        if (String(options[i][1]).toLocaleLowerCase(lang).startsWith(letter)) return setActive(i);
      }
    }
  }

  return (
    <span className={`morph-select ${className}`}>
      <button
        ref={button}
        id={id}
        type="button"
        role="combobox"
        className={`morph-trigger ${index < 0 ? "no-value" : ""}`}
        aria-haspopup="listbox"
        aria-expanded={open && !closing}
        aria-controls={listId}
        aria-activedescendant={open ? `${listId}-${active}` : undefined}
        aria-label={label}
        {...aria}
        onClick={() => (open && !closing ? close() : openList())}
        onKeyDown={onKeyDown}
      >
        {face}
      </button>
      {open && (
        <span
          ref={panel}
          className={`morph-panel ${place.up ? "up" : ""} ${closing ? "closing" : ""}`}
          style={place.style}
        >
          <span className="morph-head" aria-hidden="true" onClick={() => close()}>
            {face}
          </span>
          <ul id={listId} role="listbox" aria-label={label}>
            {options.map(([v, text], i) => (
              <li
                key={v}
                id={`${listId}-${i}`}
                data-index={i}
                role="option"
                aria-selected={i === index}
                className={i === active ? "active" : ""}
                onPointerEnter={() => setActive(i)}
                onClick={() => choose(i)}
              >
                <span>{text}</span>
                {i === index && <Icon name="check" size={16} />}
              </li>
            ))}
          </ul>
        </span>
      )}
    </span>
  );
}
