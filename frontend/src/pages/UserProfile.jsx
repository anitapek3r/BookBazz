import { useEffect, useState } from "react";
import MorphSelect from "../components/MorphSelect";
import { Navigate, useParams, useSearchParams } from "react-router-dom";
import api from "../api/client";
import { useAuth } from "../auth/AuthContext";
import EmptyState from "../components/EmptyState";
import ListingCard from "../components/ListingCard";
import PixelTabs from "../components/PixelTabs";
import Pagination from "../components/Pagination";
import { BlockDialog, ReportDialog } from "../components/Safety";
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
  const [dialog, setDialog] = useState(""); // "report" | "block"
  const blocked = Boolean(profile?.blocked_by_me);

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
    let stale = false; // something else was chosen before this answer came
    setBooks(null);
    api
      .get(`/users/${id}/listings/`, { params: { library, ordering, page } })
      .then((res) => !stale && setBooks(res.data))
      .catch((err) => {
        if (stale) return;
        if (err.response?.status === 404 && page !== 1)
          setParams({ library, ordering }, { replace: true }); // no such page
        else setBooks({ count: 0, results: [] });
      });
    return () => {
      stale = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id, library, ordering, page, blocked]);

  if (String(user.id) === id) return <Navigate to="/profile" replace />;
  if (missing) return <NotFound />;
  if (!profile) return <Spinner />;

  const set = (updates) => setParams({ library, ordering, ...updates });

  const loadProfile = () =>
    api
      .get(`/users/${id}/`)
      .then((res) => setProfile(res.data))
      .catch(() => {});
  const unblock = () =>
    api
      .delete(`/blocks/${id}/`)
      .then(loadProfile)
      .catch(() => {});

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
          <div className="profile-safety">
            <button type="button" className="text-button" onClick={() => setDialog("report")}>
              {t("Report")}
            </button>
            {!blocked && (
              <button type="button" className="text-button" onClick={() => setDialog("block")}>
                {t("Block")}
              </button>
            )}
          </div>
        </div>
      </header>
      <ReportDialog
        target={dialog === "report" ? { kind: "USER", id: profile.id } : null}
        onClose={() => setDialog("")}
      />
      <BlockDialog
        person={dialog === "block" ? profile : null}
        onClose={() => setDialog("")}
        onBlocked={() => {
          setDialog("");
          loadProfile();
        }}
      />
      {blocked && (
        <p className="notice blocked-notice">
          {t("You blocked {name}.", { name: profile.display_name })}{" "}
          <button type="button" className="btn btn-small" onClick={unblock}>
            {t("Unblock")}
          </button>
        </p>
      )}

      <div className="library-bar" hidden={blocked}>
        <PixelTabs
          label={t("Libraries")}
          value={library}
          onChange={(v) => set({ library: v })}
          tabs={[
            { value: "SELL", label: t("Selling"), count: profile.selling_count },
            { value: "BUY", label: t("Wishlist"), count: profile.wishlist_count },
          ]}
        />
        <label htmlFor="library-sort" className="visually-hidden">
          {t("Sort")}
        </label>
        <MorphSelect
          id="library-sort"
          value={ordering}
          options={LIBRARY_SORTS.map(([value, label]) => [value, t(label)])}
          onChange={(v) => set({ ordering: v })}
        />
      </div>

      {blocked ? null : !books ? (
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
