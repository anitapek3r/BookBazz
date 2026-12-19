import Icon from "./Icon";
import { useEffect, useState } from "react";
import api, { errorMessage } from "../api/client";
import { translate as t } from "../i18n";

/**
 * Choose a wishlist book's cover from Open Library (GET /api/covers/search/).
 * Searches by itself shortly after you stop typing the title (and author); click a cover to choose it.
 * value = the chosen cover URL ("" = none); onChange(url).
 */
export default function CoverPicker({ title, author, value, onChange }) {
  const [results, setResults] = useState(null); // null = not searched yet
  const [status, setStatus] = useState("idle"); // idle | searching | done | error
  const [error, setError] = useState("");

  const query = title.trim();
  useEffect(() => {
    if (query.length < 3) {
      setResults(null);
      setStatus("idle");
      return undefined;
    }
    let stale = false;
    const t = setTimeout(async () => {
      setStatus("searching");
      setError("");
      try {
        const res = await api.get("/covers/search/", { params: { title: query, author: author.trim() } });
        if (!stale) {
          setResults(res.data.results);
          setStatus("done");
        }
      } catch (err) {
        if (!stale) {
          setError(errorMessage(err));
          setStatus("error");
        }
      }
    }, 700);
    return () => {
      stale = true;
      clearTimeout(t);
    };
  }, [query, author]);

  const chosenInResults = results?.some((r) => r.cover_url === value);

  return (
    <div className="cover-picker">
      {status === "idle" && (
        <p className="muted">{t("Type the title (and author) above and the covers will show up here.")}</p>
      )}
      {status === "searching" && (
        <p className="muted" role="status">
          {t("Looking for covers on Open Library…")}
        </p>
      )}
      {status === "error" && <p className="form-error">{error}</p>}
      {status === "done" && results.length === 0 && (
        <p className="muted">{t("No covers found. Check the title, or upload your own photo below.")}</p>
      )}

      {(results?.length > 0 || value) && (
        <div className="cover-options" role="radiogroup" aria-label={t("Choose a cover")}>
          {value && !chosenInResults && (
            <CoverOption
              url={value}
              thumb={value}
              label={t("Your chosen cover")}
              checked
              onPick={() => onChange(value)}
            />
          )}
          {results?.map((r) => (
            <CoverOption
              key={r.cover_url}
              url={r.cover_url}
              thumb={r.thumb_url}
              label={`${r.title}${r.author ? `, ${r.author}` : ""}${r.year ? ` (${r.year})` : ""}`}
              checked={r.cover_url === value}
              onPick={() => onChange(r.cover_url)}
            />
          ))}
        </div>
      )}
      {value && (
        <button type="button" className="btn btn-ghost btn-small" onClick={() => onChange("")}>
          {t("No cover")}
        </button>
      )}
      <p className="cover-credit muted">{t("Covers from Open Library")}</p>
    </div>
  );
}

function CoverOption({ thumb, label, checked, onPick }) {
  return (
    <button
      type="button"
      role="radio"
      aria-checked={checked}
      aria-label={label}
      title={label}
      className={`cover-option ${checked ? "is-chosen" : ""}`}
      onClick={onPick}
    >
      <img src={thumb} alt="" loading="lazy" onError={(e) => (e.currentTarget.closest("button").hidden = true)} />
      {checked && (
        <span className="cover-check" aria-hidden="true">
          <Icon name="check" size={16} />
        </span>
      )}
    </button>
  );
}
