import { useLayoutEffect, useRef } from "react";
import { translate as t } from "../i18n";
import { genreLabel, sortGenres } from "../lib/labels";
import Icon from "./Icon";

const MOVE = { duration: 300, easing: "cubic-bezier(0.16, 1, 0.3, 1)" };

/**
 * Genre tags: the chosen ones sit in the box on top (✕ takes one out), the others below; pressing one moves it up.
 * A tag slides from where it was to its new place. genres: all of them; chosen: ids in the order they were chosen.
 */
export default function GenreTags({ genres, chosen, onToggle }) {
  const area = useRef(null);
  const before = useRef(null); // where every tag was before the last press

  function toggle(id) {
    before.current = places(area.current);
    onToggle(id);
  }

  // slide each tag from its old place to the new one
  useLayoutEffect(() => {
    const old = before.current;
    before.current = null;
    if (!old || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    for (const [id, now] of places(area.current)) {
      const was = old.get(id);
      if (!was) continue;
      const [dx, dy] = [was.left - now.left, was.top - now.top];
      if (dx || dy) now.element.animate([{ transform: `translate(${dx}px, ${dy}px)` }, { transform: "none" }], MOVE);
    }
  }, [chosen]);

  const byId = new Map(genres.map((g) => [g.id, g]));
  const picked = chosen.map(Number).filter((id) => byId.has(id));
  const others = sortGenres(genres).filter((g) => !picked.includes(g.id));
  return (
    <div className="genre-tags" ref={area}>
      <div className="tags-chosen">
        {picked.length === 0 && <span className="tags-empty">{t("Choose from the list below")}</span>}
        {picked.map((id) => {
          const name = genreLabel(byId.get(id).name);
          return (
            <span key={id} className="tag tag-chosen" data-tag={id}>
              {name}
              <button type="button" onClick={() => toggle(id)} aria-label={t("Remove {genre}", { genre: name })}>
                <Icon name="close" size={14} />
              </button>
            </span>
          );
        })}
      </div>
      {others.length > 0 && (
        <div className="tags-choices">
          {others.map((g) => (
            <button key={g.id} type="button" className="tag" data-tag={g.id} onClick={() => toggle(g.id)}>
              {genreLabel(g.name)}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

function places(area) {
  const found = new Map();
  for (const element of area.querySelectorAll("[data-tag]")) {
    const { left, top } = element.getBoundingClientRect();
    found.set(element.dataset.tag, { element, left, top });
  }
  return found;
}
