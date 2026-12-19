import { useEffect, useState } from "react";
import { Navigate, useParams, useSearchParams } from "react-router-dom";
import api from "../api/client";
import { useAuth } from "../auth/AuthContext";
import EmptyState from "../components/EmptyState";
import ListingCard from "../components/ListingCard";
import Pagination from "../components/Pagination";
import Spinner from "../components/Spinner";
import NotFound from "./NotFound";
import { formatDate } from "../lib/labels";
import profilePic from "../assets/profile-pic.png";
import "../styles/profile.css";
import "../styles/bookshelf.css";
import { translate as t, N_ } from "../i18n";

export const LIBRARY_SORTS = [
  ["newest", N_("Newest first")],
  ["title", N_("Title A–Z")],
  ["-title", N_("Title Z–A")],
  ["author", N_("Author A–Z")],
  ["-author", N_("Author Z–A")],
];

/** Someone else's public profile: their active Selling library and Buying library (wishlist). */
export default function UserProfile() {
  const { id } = useParams();
  const { user } = useAuth();
  const [params, setParams] = useSearchParams();
  const [profile, setProfile] = useState(null);
  const [missing, setMissing] = useState(false);
  const [books, setBooks] = useState(null);

  const library = params.get("library") === "BUY" ? "BUY" : "SELL";
  const ordering = params.get("ordering") || "newest";
  const page = Number(params.get("page") || 1);

  useEffect(() => {
    api
      .get(`/users/${id}/`)
      .then((res) => setProfile(res.data))
      .catch(() => setMissing(true));
  }, [id]);

  useEffect(() => {
    setBooks(null);
    api
      .get(`/users/${id}/listings/`, { params: { library, ordering, page } })
      .then((res) => setBooks(res.data))
      .catch(() => setBooks({ count: 0, results: [] }));
  }, [id, library, ordering, page]);

  if (String(user.id) === id) return <Navigate to="/profile" replace />;
  if (missing) return <NotFound />;
  if (!profile) return <Spinner />;

  const set = (updates) => setParams({ library, ordering, ...updates });

  return (
    <div className="page">
      <header className="profile-head">
        <img src={profilePic} alt="" className="profile-pic" />
        <div>
          <h1 dir="auto">{profile.display_name}</h1>
          <p className="muted">
            {t("Reading with BookBazz since {date}", { date: formatDate(profile.date_joined) }, profile.gender)}
          </p>
          {profile.pickup_cities?.length > 0 && (
            <p className="pickup-line">
              <strong>{t("Pickup:")}</strong> <span dir="auto">{profile.pickup_cities.join(", ")}</span>
            </p>
          )}
        </div>
      </header>

      <div className="library-bar">
        <div className="library-tabs" role="tablist" aria-label={t("Libraries")}>
          <button type="button" role="tab" aria-selected={library === "SELL"} onClick={() => set({ library: "SELL" })}>
            {t("Selling")} <span className="count">{profile.selling_count}</span>
          </button>
          <button type="button" role="tab" aria-selected={library === "BUY"} onClick={() => set({ library: "BUY" })}>
            {t("Wishlist")} <span className="count">{profile.wishlist_count}</span>
          </button>
        </div>
        <label htmlFor="library-sort" className="visually-hidden">
          {t("Sort")}
        </label>
        <select id="library-sort" value={ordering} onChange={(e) => set({ ordering: e.target.value })}>
          {LIBRARY_SORTS.map(([value, label]) => (
            <option key={value} value={value}>
              {t(label)}
            </option>
          ))}
        </select>
      </div>

      {!books ? (
        <Spinner />
      ) : books.results.length === 0 ? (
        <EmptyState title={library === "SELL" ? t("Nothing for sale right now") : t("Their wishlist is empty")}>
          <p className="muted">{t("Check back later.")}</p>
        </EmptyState>
      ) : (
        <>
          <div className="book-grid on-shelves">
            {books.results.map((listing) => (
              <ListingCard key={listing.id} listing={listing} showPrice={library === "SELL"} />
            ))}
          </div>
          <Pagination page={page} count={books.count} onChange={(p) => set({ page: p })} />
        </>
      )}
    </div>
  );
}
