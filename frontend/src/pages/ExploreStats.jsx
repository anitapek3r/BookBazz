import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import api from "../api/client";
import BookAgent from "../components/BookAgent";
import EmptyState from "../components/EmptyState";
import BookCover, { coverOf } from "../components/BookCover";
import Pagination from "../components/Pagination";
import Spinner from "../components/Spinner";
import StatsBar from "../components/StatsBar";
import { formatDate, formatPrice } from "../lib/labels";
import "../styles/profile.css";
import "../styles/stats.css";

const HISTORY_PAGE_SIZE = 10;

const HISTORY_TABS = [
  ["BOUGHT", "Bought"],
  ["SOLD", "Sold"],
];

/** /profile/stats — "Explore My Stats": numbers, genre chart, Bazz the book agent and purchase/sale history (10 per page). */
export default function ExploreStats() {
  const [params, setParams] = useSearchParams();
  const [insights, setInsights] = useState(null);
  const [history, setHistory] = useState(null);
  const tab = params.get("history") === "SOLD" ? "SOLD" : "BOUGHT";
  const page = Number(params.get("page") || 1);

  useEffect(() => {
    api.get("/profile/insights/").then((res) => setInsights(res.data));
  }, []);

  useEffect(() => {
    setHistory(null);
    api
      .get("/listings/", { params: { status: tab, ordering: "closed", page, page_size: HISTORY_PAGE_SIZE } })
      .then((res) => setHistory(res.data))
      .catch(() => setHistory({ count: 0, results: [] }));
  }, [tab, page]);

  return (
    <div className="page explore">
      <p className="back-link">
        <Link to="/profile">← My profile</Link>
      </p>
      <h1>My stats</h1>

      <StatsBar stats={insights} />

      <div className="charts">
        <section className="panel chart-panel" aria-labelledby="genres-title">
          <h2 id="genres-title">Genres you've bought</h2>
          {!insights ? <Spinner /> : <GenreChart rows={insights.genres_bought} />}
        </section>
        <BookAgent />
      </div>

      <section aria-labelledby="history-title" className="history">
        <div className="library-bar">
          <h2 id="history-title" className="visually-hidden">
            History
          </h2>
          <div className="library-tabs" role="tablist" aria-label="History">
            {HISTORY_TABS.map(([value, label]) => (
              <button
                key={value}
                type="button"
                role="tab"
                aria-selected={tab === value}
                onClick={() => setParams({ history: value })}
              >
                {label}
                {insights && (
                  <span className="count">{value === "SOLD" ? insights.books_sold : insights.books_bought}</span>
                )}
              </button>
            ))}
          </div>
        </div>
        {!history ? (
          <Spinner />
        ) : history.results.length === 0 ? (
          <EmptyState title={tab === "SOLD" ? "Nothing sold yet" : "Nothing bought yet"}>
            <p className="muted">
              When you mark a book as {tab === "SOLD" ? "Sold" : "Bought"} on your profile, it shows up here.
            </p>
          </EmptyState>
        ) : (
          <>
            <ul className="history-list">
              {history.results.map((listing) => (
                <HistoryRow key={listing.id} listing={listing} />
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
    </div>
  );
}

function HistoryRow({ listing }) {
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
          {listing.is_bundle && `, bundle of ${listing.book_count} books`}
        </span>
        <span className="history-genres muted">{listing.genre_names.join(", ")}</span>
      </div>
      <div className="history-deal">
        <strong>{formatPrice(listing.final_price)}</strong>
        <span className="muted">{formatDate(listing.closed_at)}</span>
      </div>
    </li>
  );
}

/** Horizontal bars: books bought per genre (a bundle counts its books). */
function GenreChart({ rows }) {
  if (!rows.length) return <p className="muted chart-empty">Mark books as Bought to see your favorite genres here.</p>;
  const max = Math.max(...rows.map((r) => r.books));
  const total = rows.reduce((sum, r) => sum + r.books, 0);
  return (
    <ol className="genre-chart">
      {rows.slice(0, 10).map((r, i) => (
        <li key={r.genre}>
          <span className="genre-name">{r.genre}</span>
          <span className="genre-bar-track">
            <span className={`genre-bar ${i === 0 ? "top" : ""}`} style={{ width: `${(r.books / max) * 100}%` }} />
          </span>
          <span className="genre-count">
            {r.books}
            <span className="visually-hidden"> books, {Math.round((r.books / total) * 100)}%</span>
          </span>
        </li>
      ))}
    </ol>
  );
}
