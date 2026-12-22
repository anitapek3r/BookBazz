import Icon from "../components/Icon";
import MorphSelect from "../components/MorphSelect";
import LivingGradient from "../components/LivingGradient";
import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import api, { errorMessage } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import BookStack from "../components/BookStack";
import CityPicker from "../components/CityPicker";
import EmptyState from "../components/EmptyState";
import ListingCard from "../components/ListingCard";
import WavingMascot from "../components/WavingMascot";
import Pagination from "../components/Pagination";
import Spinner from "../components/Spinner";
import {
  CONDITIONS,
  LANGUAGES,
  conditionLabel,
  formatPrice,
  genreLabel,
  languageLabel,
  sortGenres,
} from "../lib/labels";
import "../styles/market.css";
import { translate as t, translatePlural as tn, N_ } from "../i18n";

const RADII = [10, 25, 50, 100];

const SORTS = [
  ["newest", N_("Newest first")],
  ["price", N_("Price: low to high")],
  ["-price", N_("Price: high to low")],
]; // labels are translated when shown

const BUNDLE_CHOICES = [
  ["", N_("Books and bundles")],
  ["true", N_("Only bundles")],
  ["false", N_("Only single books")],
];

export default function Market() {
  // All filters live in the URL, so Back/Forward and shared links keep them.
  const [params, setParams] = useSearchParams();
  const [genres, setGenres] = useState([]);
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const { user } = useAuth(); // null = a visitor
  const searched = params.get("search") || "";
  const [search, setSearch] = useState(searched);
  const typed = useRef(searched); // the last search that came from the box
  const [filtersOpen, setFiltersOpen] = useState(false);

  const page = Number(params.get("page") || 1);
  const query = params.toString();

  useEffect(() => {
    api.get("/genres/").then((res) => setGenres(res.data));
  }, []);

  useEffect(() => {
    let stale = false; // the filters changed again before this answer came
    setError("");
    api
      .get(`/market/?${query}`)
      .then((res) => !stale && setData(res.data))
      .catch((err) => {
        if (stale) return;
        // a page that no longer exists (books were sold, or an old link): show the first one
        if (err.response?.status === 404 && params.has("page")) change({}, { replace: true });
        else setError(errorMessage(err));
      });
    return () => {
      stale = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [query]);

  // A search that didn't come from the box (a link from Bazz, Back, "Clear filters"): show it in the box.
  useEffect(() => {
    if (searched === typed.current) return;
    typed.current = searched;
    setSearch(searched);
  }, [searched]);

  // Search as you type (after a short pause).
  useEffect(() => {
    const t = setTimeout(() => {
      if (searched === search.trim()) return;
      typed.current = search.trim();
      change({ search: search.trim() || null });
    }, 350);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [search, query]);

  function change(updates, { keepPage = false, replace = false } = {}) {
    const next = new URLSearchParams(params);
    for (const [key, value] of Object.entries(updates)) {
      next.delete(key);
      if (Array.isArray(value)) value.forEach((v) => next.append(key, v));
      else if (value !== null && value !== undefined && value !== "") next.set(key, value);
    }
    if (!keepPage) next.delete("page");
    setParams(next, { replace });
  }

  function toggle(key, value) {
    const current = params.getAll(key);
    change({ [key]: current.includes(value) ? current.filter((v) => v !== value) : [...current, value] });
  }

  const minPrice = params.get("min_price");
  const maxPrice = params.get("max_price");
  const priceText =
    minPrice && maxPrice
      ? t("{min} to {max}", { min: formatPrice(minPrice), max: formatPrice(maxPrice) })
      : minPrice
        ? t("from {min}", { min: formatPrice(minPrice) })
        : maxPrice
          ? t("up to {max}", { max: formatPrice(maxPrice) })
          : "";

  const activeFilters =
    params.getAll("language").length +
    params.getAll("condition").length +
    params.getAll("genre").length +
    (params.get("is_bundle") ? 1 : 0) +
    (priceText ? 1 : 0) +
    (params.get("near_lat") ? 1 : 0);
  const nearName = params.get("near");
  const radius = params.get("radius_km") || "25";

  return (
    <div className="page market">
      <div className="market-head">
        <LivingGradient />
        <div className="market-intro">
          <h1>{t("Book Market")}</h1>
          <p>
            {t(
              "Sell the books that sit and collect dust at home. Or even better, trade or buy a book that needs a new home.",
            )}
          </p>
          <div className="market-search">
            <label htmlFor="market-search" className="visually-hidden">
              {t("Search by title, series or author")}
            </label>
            <Icon name="search" size={20} />
            <input
              id="market-search"
              type="search"
              placeholder={t("Search by title, series or author")}
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
        </div>
        <div className="market-art" aria-hidden="true">
          <WavingMascot size={132} />
          <BookStack rows={3} />
        </div>
      </div>

      <div className="market-bar">
        <p className="muted results-count" aria-live="polite">
          {data && (
            <>
              {tn("{count} listing", "{count} listings", data.count)}
              {params.get("search") && ` ${t("for “{search}”", { search: params.get("search") })}`}
              {nearName && ` ${t("within {km} km of {city}", { km: radius, city: nearName })}`}
              {priceText && `, ${priceText}`}
            </>
          )}
        </p>
        <div className="market-tools">
          <button
            type="button"
            className="btn btn-small filters-toggle"
            aria-expanded={filtersOpen}
            aria-controls="market-filters"
            onClick={() => setFiltersOpen(!filtersOpen)}
          >
            <Icon name="filter" size={16} />
            {t("Filters")}
            {activeFilters > 0 && <span className="badge">{activeFilters}</span>}
          </button>
          <label htmlFor="market-sort" className="visually-hidden">
            {t("Sort")}
          </label>
          <MorphSelect
            id="market-sort"
            value={params.get("ordering") || "newest"}
            options={SORTS.map(([value, label]) => [value, t(label)])}
            onChange={(v) => change({ ordering: v === "newest" ? null : v })}
          />
        </div>
      </div>

      <div className="market-body">
        <aside id="market-filters" className={`filters panel ${filtersOpen ? "open" : ""}`} aria-label={t("Filters")}>
          <fieldset>
            <legend>{t("Language")}</legend>
            {LANGUAGES.map(([code]) => (
              <label key={code} className="check">
                <input
                  type="checkbox"
                  checked={params.getAll("language").includes(code)}
                  onChange={() => toggle("language", code)}
                />
                {languageLabel(code)}
              </label>
            ))}
          </fieldset>

          <fieldset>
            <legend>{t("Condition")}</legend>
            {CONDITIONS.map(([code]) => (
              <label key={code} className="check">
                <input
                  type="checkbox"
                  checked={params.getAll("condition").includes(code)}
                  onChange={() => toggle("condition", code)}
                />
                {conditionLabel(code)}
              </label>
            ))}
          </fieldset>

          <fieldset>
            <legend>{t("Bundles")}</legend>
            {BUNDLE_CHOICES.map(([value, label]) => (
              <label key={label} className="check">
                <input
                  type="radio"
                  name="is_bundle"
                  checked={(params.get("is_bundle") || "") === value}
                  onChange={() => change({ is_bundle: value || null })}
                />
                {t(label)}
              </label>
            ))}
          </fieldset>

          {priceText && (
            <fieldset className="near-filter">
              <legend>{t("Price")}</legend>
              <p className="near-chip">
                <span>{priceText}</span>
                <button
                  type="button"
                  aria-label={t("Stop filtering by price")}
                  onClick={() => change({ min_price: null, max_price: null })}
                >
                  <Icon name="close" size={14} />
                </button>
              </p>
            </fieldset>
          )}

          {/* the city search is for readers; a visitor only sees this filter when a link already chose a city */}
          {(user || nearName) && (
            <fieldset className="near-filter">
              <legend>{t("Near a city")}</legend>
              {nearName ? (
                <>
                  <p className="near-chip">
                    <span dir="auto">{nearName}</span>
                    <button
                      type="button"
                      aria-label={t("Stop filtering near {city}", { city: nearName })}
                      onClick={() => change({ near: null, near_lat: null, near_lon: null, radius_km: null })}
                    >
                      <Icon name="close" size={14} />
                    </button>
                  </p>
                  <label htmlFor="near-radius" className="visually-hidden">
                    {t("Distance")}
                  </label>
                  <MorphSelect
                    id="near-radius"
                    value={radius}
                    options={RADII.map((km) => [km, t("Within {km} km", { km })])}
                    onChange={(km) => change({ radius_km: String(km) })}
                  />
                </>
              ) : (
                <CityPicker
                  id="near-city"
                  label={t("Near a city")}
                  onPick={(city) =>
                    change({ near: city.name, near_lat: city.latitude, near_lon: city.longitude, radius_km: radius })
                  }
                />
              )}
            </fieldset>
          )}

          <fieldset>
            <legend>{t("Genre")}</legend>
            <div className="genre-list">
              {sortGenres(genres).map((g) => (
                <label key={g.id} className="check">
                  <input
                    type="checkbox"
                    checked={params.getAll("genre").includes(String(g.id))}
                    onChange={() => toggle("genre", String(g.id))}
                  />
                  {genreLabel(g.name)}
                </label>
              ))}
            </div>
          </fieldset>

          {activeFilters > 0 && (
            <button
              type="button"
              className="btn btn-small"
              onClick={() =>
                change({
                  search: null,
                  language: [],
                  condition: [],
                  genre: [],
                  is_bundle: null,
                  min_price: null,
                  max_price: null,
                  near: null,
                  near_lat: null,
                  near_lon: null,
                  radius_km: null,
                })
              }
            >
              {t("Clear filters")}
            </button>
          )}
        </aside>

        <section className="market-results" aria-live="polite">
          {error && <p className="form-error">{error}</p>}
          {!data && !error && <Spinner />}
          {data && (
            <>
              {data.results.length === 0 ? (
                <EmptyState title={t("No books here yet")}>
                  <p className="muted">{t("Try another search, or remove some filters.")}</p>
                </EmptyState>
              ) : (
                <div className="book-grid">
                  {data.results.map((listing) => (
                    <ListingCard key={listing.id} listing={listing} />
                  ))}
                </div>
              )}
              <Pagination
                page={page}
                count={data.count}
                onChange={(p) => {
                  change({ page: p > 1 ? p : null }, { keepPage: true });
                  window.scrollTo({ top: 0 });
                }}
              />
            </>
          )}
        </section>
      </div>
    </div>
  );
}
