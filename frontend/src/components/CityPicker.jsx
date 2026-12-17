import { useState } from "react";
import api, { errorMessage } from "../api/client";
import { translate as t } from "../i18n";

/**
 * Find a city on OpenStreetMap (through our /api/places/search/) and pick one.
 * Searches only when you press Find (OpenStreetMap's free service asks apps not to search on every key press).
 * onPick({name, full_name, latitude, longitude})
 */
export default function CityPicker({ onPick, id = "city-search", label, busy = false }) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState(null);
  const [error, setError] = useState("");
  const [searching, setSearching] = useState(false);

  async function search(e) {
    e.preventDefault();
    if (query.trim().length < 2) {
      setError(t("Type at least 2 letters."));
      return;
    }
    setSearching(true);
    setError("");
    try {
      const res = await api.get("/places/search/", { params: { q: query.trim() } });
      setResults(res.data.results);
    } catch (err) {
      setError(errorMessage(err));
      setResults(null);
    } finally {
      setSearching(false);
    }
  }

  return (
    <div className="city-picker">
      <form className="city-search" onSubmit={search} role="search">
        <label htmlFor={id} className="visually-hidden">
          {label || t("City")}
        </label>
        <input
          id={id}
          type="search"
          placeholder={t("Type a city, e.g. Haifa")}
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          autoComplete="off"
        />
        <button type="submit" className="btn btn-small" disabled={searching}>
          {searching ? t("Finding…") : t("Find")}
        </button>
      </form>
      {error && <p className="form-error">{error}</p>}
      {results && results.length === 0 && <p className="muted">{t("No city found. Check the spelling.")}</p>}
      {results && results.length > 0 && (
        <ul className="city-results">
          {results.map((city) => (
            <li key={city.full_name}>
              <button type="button" disabled={busy} onClick={() => onPick(city)}>
                <strong dir="auto">{city.name}</strong>
                <span className="muted" dir="auto">
                  {city.full_name}
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
      <p className="osm-credit muted">{t("City search © OpenStreetMap contributors")}</p>
    </div>
  );
}
