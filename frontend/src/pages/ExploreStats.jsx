import Icon from "../components/Icon";
import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import api from "../api/client";
import BookAgent from "../components/BookAgent";
import DeleteDialog from "../components/DeleteDialog";
import FinalPriceDialog from "../components/FinalPriceDialog";
import EmptyState from "../components/EmptyState";
import BookCover, { coverOf } from "../components/BookCover";
import PixelTabs from "../components/PixelTabs";
import Pagination from "../components/Pagination";
import Spinner from "../components/Spinner";
import StatsBar from "../components/StatsBar";
import { fillFrom } from "../lib/originFill";
import { formatDate, formatPrice, genreLabel } from "../lib/labels";
import "../styles/profile.css";
import "../styles/stats.css";
import { translate as t, N_ } from "../i18n";

const HISTORY_PAGE_SIZE = 10;

const HISTORY_TABS = [
  ["BOUGHT", N_("Bought")],
  ["SOLD", N_("Sold")],
  ["HIDDEN", N_("Removed")], // by a moderator
];
const COUNTS = { BOUGHT: "books_bought", SOLD: "books_sold", HIDDEN: "removed" };
const EMPTY = {
  BOUGHT: [N_("Nothing bought yet"), N_("When you mark a book as Bought on your profile, it shows up here.")],
  SOLD: [N_("Nothing sold yet"), N_("When you mark a book as Sold on your profile, it shows up here.")],
  HIDDEN: [N_("Nothing was removed"), N_("If a moderator removes one of your books, it shows up here.")],
};

/** /profile/stats — "Explore My Stats": numbers, genre chart, Bazz the book agent and purchase/sale history (10 per page). */
export default function ExploreStats() {
  const [params, setParams] = useSearchParams();
  const [insights, setInsights] = useState(null);
  const [history, setHistory] = useState(null);
  const [deleting, setDeleting] = useState(null);
  const [pricing, setPricing] = useState(null); // the book whose final price is being corrected
  const [changes, setChanges] = useState(0); // goes up after a delete or another price: load everything again
  const tab = params.get("history") in COUNTS ? params.get("history") : "BOUGHT";
  const page = Number(params.get("page") || 1);

  useEffect(() => {
    api.get("/profile/insights/").then((res) => setInsights(res.data));
  }, [changes]);

  useEffect(() => {
    let stale = false; // something else was chosen before this answer came
    setHistory(null);
    api
      .get("/listings/", {
        params: { status: tab, ordering: tab === "HIDDEN" ? "newest" : "closed", page, page_size: HISTORY_PAGE_SIZE },
      })
      .then((res) => !stale && setHistory(res.data))
      .catch((err) => {
        if (stale) return;
        if (err.response?.status === 404 && page !== 1)
          setParams({ history: tab }, { replace: true }); // no such page
        else setHistory({ count: 0, results: [] });
      });
    return () => {
      stale = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tab, page, changes]);

  return (
    <div className="page explore">
      <p className="back-link">
        <Link to="/profile">
          <Icon name="back" className="arrow" /> {t("My profile")}
        </Link>
      </p>
      <h1>{t("My stats")}</h1>

      <StatsBar stats={insights} />

      <div className="charts">
        <section className="panel chart-panel" aria-labelledby="genres-title">
          <h2 id="genres-title">{t("Genres you've bought")}</h2>
          {!insights ? <Spinner /> : <GenreChart rows={insights.genres_bought} />}
        </section>
        <BookAgent />
      </div>

      <section aria-labelledby="history-title" className="history">
        <div className="library-bar">
          <h2 id="history-title" className="visually-hidden">
            {t("History")}
          </h2>
          <PixelTabs
            label={t("History")}
            value={tab}
            onChange={(value) => setParams({ history: value })}
            tabs={HISTORY_TABS.map(([value, label]) => ({
              value,
              label: t(label),
              count: insights?.[COUNTS[value]],
            }))}
          />
        </div>
        {!history ? (
          <Spinner />
        ) : history.results.length === 0 ? (
          <EmptyState title={t(EMPTY[tab][0])}>
            <p className="muted">{t(EMPTY[tab][1])}</p>
          </EmptyState>
        ) : (
          <>
            <ul className="history-list">
              {history.results.map((listing) => (
                <HistoryRow
                  key={listing.id}
                  listing={listing}
                  onPrice={() => setPricing(listing)}
                  onDelete={() => setDeleting(listing)}
                />
              ))}
            </ul>
            <Pagination
              page={page}
              count={history.count}
              pageSize={HISTORY_PAGE_SIZE}
              onChange={(p) => setParams({ history: tab, page: p })}
            />
          </>
        )}
      </section>
      <FinalPriceDialog
        listing={pricing}
        onDone={(message) => {
          setPricing(null);
          if (message) setChanges((n) => n + 1);
        }}
      />
      <DeleteDialog
        listing={deleting}
        onDone={(message) => {
          setDeleting(null);
          if (message) setChanges((n) => n + 1);
        }}
      />
    </div>
  );
}

function HistoryRow({ listing, onPrice, onDelete }) {
  const cover = coverOf(listing);
  return (
    <li className="history-row">
      <Link to={`/listings/${listing.id}`} className="my-book-cover" tabIndex={-1} aria-hidden="true">
        <BookCover src={cover} size={44} />
      </Link>
      <div className="history-info">
        <Link to={`/listings/${listing.id}`} className="my-book-title" dir="auto">
          {listing.title}
        </Link>
        <span className="muted" dir="auto">
          {listing.author}
          {listing.is_bundle && `, ${t("bundle of {count} books", { count: listing.book_count })}`}
        </span>
        <span className="history-genres muted">{listing.genre_names.map(genreLabel).join(", ")}</span>
      </div>
      {listing.status === "HIDDEN" ? (
        <span className="tag tag-closed history-removed">{t("Removed by a moderator")}</span>
      ) : (
        <div className="history-deal">
          <strong>{listing.traded ? t("Traded") : formatPrice(listing.final_price)}</strong>
          <span className="muted">{formatDate(listing.closed_at)}</span>
        </div>
      )}
      <div className="history-actions">
        {listing.status !== "HIDDEN" && (
          <button
            type="button"
            className="btn btn-small origin-fill fill-green"
            onPointerEnter={fillFrom}
            onPointerDown={fillFrom}
            onClick={onPrice}
          >
            {t("Edit price")}
          </button>
        )}
        <button
          type="button"
          className="btn btn-small btn-danger origin-fill fill-red"
          onPointerEnter={fillFrom}
          onPointerDown={fillFrom}
          onClick={onDelete}
        >
          {t("Delete")}
        </button>
      </div>
    </li>
  );
}

/** Horizontal bars: books bought per genre (a bundle counts its books). */
function GenreChart({ rows }) {
  if (!rows.length) {
    return <p className="muted chart-empty">{t("Mark books as Bought to see your favorite genres here.")}</p>;
  }
  const max = Math.max(...rows.map((r) => r.books));
  const total = rows.reduce((sum, r) => sum + r.books, 0);
  return (
    <ol className="genre-chart">
      {rows.slice(0, 10).map((r, i) => (
        <li key={r.genre}>
          <span className="genre-name">{genreLabel(r.genre)}</span>
          <span className="genre-bar-track">
            <span className={`genre-bar ${i === 0 ? "top" : ""}`} style={{ width: `${(r.books / max) * 100}%` }} />
          </span>
          <span className="genre-count">
            {r.books}
            <span className="visually-hidden">
              {" "}
              {t("books, {percent}%", { percent: Math.round((r.books / total) * 100) })}
            </span>
          </span>
        </li>
      ))}
    </ol>
  );
}
