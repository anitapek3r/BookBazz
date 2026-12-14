import { useCallback, useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import api, { errorMessage, mediaUrl } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import EmptyState from "../components/EmptyState";
import Mascot from "../components/Mascot";
import Modal from "../components/Modal";
import Pagination from "../components/Pagination";
import Spinner from "../components/Spinner";
import { conditionLabel, formatDate, formatPrice } from "../lib/labels";
import { LIBRARY_SORTS } from "./UserProfile";
import "../styles/profile.css";

/** My profile: stats, Selling library and Wishlist (Buying library) with all the management actions. */
export default function Profile() {
  const { user, logout } = useAuth();
  const [params, setParams] = useSearchParams();
  const [stats, setStats] = useState(null);
  const [books, setBooks] = useState(null);
  const [closing, setClosing] = useState(null); // listing being marked Sold/Bought
  const [deleting, setDeleting] = useState(null);
  const [toast, setToast] = useState("");

  const library = params.get("library") === "BUY" ? "BUY" : "SELL";
  const show = params.get("show") || "ACTIVE"; // ACTIVE | CLOSED
  const ordering = params.get("ordering") || "newest";
  const page = Number(params.get("page") || 1);
  const closedStatus = library === "SELL" ? "SOLD" : "BOUGHT";

  const loadStats = useCallback(() => api.get("/profile/stats/").then((res) => setStats(res.data)), []);
  const loadBooks = useCallback(() => {
    setBooks(null);
    return api
      .get("/listings/", { params: { library, ordering, page, status: show === "ACTIVE" ? "ACTIVE" : closedStatus } })
      .then((res) => setBooks(res.data))
      .catch(() => setBooks({ count: 0, results: [] }));
  }, [library, ordering, page, show, closedStatus]);

  useEffect(() => {
    loadStats();
  }, [loadStats]);
  useEffect(() => {
    loadBooks();
  }, [loadBooks]);
  useEffect(() => {
    if (!toast) return undefined;
    const t = setTimeout(() => setToast(""), 4000);
    return () => clearTimeout(t);
  }, [toast]);

  const set = (updates) => {
    const next = { library, show, ordering, ...updates };
    if (!("page" in updates)) delete next.page;
    setParams(next);
  };
  const refresh = () => Promise.all([loadStats(), loadBooks()]);

  async function reopen(listing) {
    try {
      await api.post(`/listings/${listing.id}/reopen/`);
      setToast(`“${listing.title}” is active again.`);
      refresh();
    } catch (err) {
      setToast(errorMessage(err));
    }
  }

  return (
    <div className="page">
      <header className="profile-head">
        <Mascot size={96} />
        <div>
          <h1 dir="auto">{user.display_name}</h1>
          <p className="muted">Reading with BookBazz since {formatDate(user.date_joined)}</p>
          <p className="muted">{user.email} (only you see this)</p>
        </div>
        <button type="button" className="btn btn-small profile-logout" onClick={logout}>
          Log out
        </button>
      </header>

      <Stats stats={stats} />

      <div className="library-bar">
        <div className="library-tabs" role="tablist" aria-label="Libraries">
          <button type="button" role="tab" aria-selected={library === "SELL"} onClick={() => set({ library: "SELL" })}>
            Selling library {stats && <span className="count">{stats.active_selling}</span>}
          </button>
          <button type="button" role="tab" aria-selected={library === "BUY"} onClick={() => set({ library: "BUY" })}>
            Wishlist {stats && <span className="count">{stats.active_wishlist}</span>}
          </button>
        </div>
        <div className="library-tools">
          <label htmlFor="show" className="visually-hidden">
            Show
          </label>
          <select id="show" value={show} onChange={(e) => set({ show: e.target.value })}>
            <option value="ACTIVE">{library === "SELL" ? "For sale" : "Still wanted"}</option>
            <option value="CLOSED">{library === "SELL" ? "Sold" : "Bought"}</option>
          </select>
          <label htmlFor="my-sort" className="visually-hidden">
            Sort
          </label>
          <select id="my-sort" value={ordering} onChange={(e) => set({ ordering: e.target.value })}>
            {LIBRARY_SORTS.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
          <Link to={`/profile/add?library=${library}`} className="btn btn-primary">
            {library === "SELL" ? "Add a book to sell" : "Add to wishlist"}
          </Link>
        </div>
      </div>

      {!books ? (
        <Spinner />
      ) : books.results.length === 0 ? (
        <EmptyState
          title={
            show === "CLOSED"
              ? library === "SELL"
                ? "Nothing sold yet"
                : "Nothing bought yet"
              : library === "SELL"
                ? "Your selling library is empty"
                : "Your wishlist is empty"
          }
        >
          {show === "ACTIVE" && (
            <>
              <p className="muted">
                {library === "SELL"
                  ? "Put up the books that collect dust at home."
                  : "Add the books you're looking for. When you trade, we match them with other readers' shelves."}
              </p>
              <Link to={`/profile/add?library=${library}`} className="btn btn-primary">
                {library === "SELL" ? "Add a book to sell" : "Add to wishlist"}
              </Link>
            </>
          )}
        </EmptyState>
      ) : (
        <>
          <ul className="my-books">
            {books.results.map((listing) => (
              <MyBookRow
                key={listing.id}
                listing={listing}
                onClose={() => setClosing(listing)}
                onReopen={() => reopen(listing)}
                onDelete={() => setDeleting(listing)}
              />
            ))}
          </ul>
          <Pagination page={page} count={books.count} onChange={(p) => set({ page: p })} />
        </>
      )}

      <CloseDialog
        listing={closing}
        onDone={(message) => {
          setClosing(null);
          if (message) {
            setToast(message);
            refresh();
          }
        }}
      />
      <DeleteDialog
        listing={deleting}
        onDone={(message) => {
          setDeleting(null);
          if (message) {
            setToast(message);
            refresh();
          }
        }}
      />
      {toast && (
        <div className="toast" role="status">
          {toast}
        </div>
      )}
    </div>
  );
}

function Stats({ stats }) {
  const items = stats
    ? [
        ["Money earned", formatPrice(stats.money_earned)],
        ["Money spent", formatPrice(stats.money_spent)],
        ["Books sold", stats.books_sold],
        ["Books bought", stats.books_bought],
        ["Favorite genre", stats.top_genre || "—"],
      ]
    : [];
  return (
    <section className="stats panel" aria-label="Your stats">
      {!stats ? (
        <Spinner />
      ) : (
        <dl>
          {items.map(([label, value]) => (
            <div key={label} className="stat">
              <dt>{label}</dt>
              <dd>{value}</dd>
            </div>
          ))}
        </dl>
      )}
    </section>
  );
}

function MyBookRow({ listing, onClose, onReopen, onDelete }) {
  const active = listing.status === "ACTIVE";
  const cover = listing.photos[0]?.image;
  return (
    <li className={`my-book ${active ? "" : "closed"}`}>
      <Link to={`/listings/${listing.id}`} className="my-book-cover" tabIndex={-1} aria-hidden="true">
        {cover ? <img src={mediaUrl(cover)} alt="" loading="lazy" /> : <Mascot size={50} />}
      </Link>
      <div className="my-book-info">
        <Link to={`/listings/${listing.id}`} className="my-book-title" dir="auto">
          {listing.title}
        </Link>
        <span className="muted" dir="auto">
          {listing.author}
        </span>
        <span className="my-book-meta">
          {listing.is_bundle && <span className="tag tag-bundle">Bundle of {listing.book_count}</span>}
          <span className="tag">{conditionLabel(listing.condition)}</span>
          {!active && (
            <span className="tag tag-closed">
              {listing.status === "SOLD" ? "Sold" : "Bought"} for {formatPrice(listing.final_price)} on{" "}
              {formatDate(listing.closed_at)}
            </span>
          )}
        </span>
      </div>
      <span className="sticker">{formatPrice(listing.price)}</span>
      <div className="my-book-actions">
        {active ? (
          <>
            <button type="button" className="btn btn-small btn-green" onClick={onClose}>
              {listing.library === "SELL" ? "Sold" : "Bought"}
            </button>
            <Link to={`/listings/${listing.id}/edit`} className="btn btn-small">
              Edit
            </Link>
          </>
        ) : (
          <button type="button" className="btn btn-small" onClick={onReopen}>
            Reopen
          </button>
        )}
        <button type="button" className="btn btn-small btn-danger" onClick={onDelete}>
          Delete
        </button>
      </div>
    </li>
  );
}

function CloseDialog({ listing, onDone }) {
  const [price, setPrice] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (listing) {
      setPrice(String(Number(listing.price)));
      setError("");
    }
  }, [listing]);
  if (!listing) return <Modal open={false} onClose={() => onDone()} title="" />;
  const selling = listing.library === "SELL";

  async function submit(e) {
    e.preventDefault();
    if (price === "" || Number(price) < 0) return setError("Enter the final price (0 or more).");
    setBusy(true);
    try {
      await api.post(`/listings/${listing.id}/close/`, { final_price: price });
      onDone(`“${listing.title}” marked as ${selling ? "sold" : "bought"}.`);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal open onClose={() => onDone()} title={selling ? "Mark as sold" : "Mark as bought"}>
      <form onSubmit={submit}>
        <p dir="auto">
          <strong>{listing.title}</strong>
          {listing.is_bundle && ` (bundle of ${listing.book_count})`}
        </p>
        {error && <p className="form-error">{error}</p>}
        <div className="field">
          <label htmlFor="final-price">{selling ? "Final selling price (₪)" : "Price you paid (₪)"}</label>
          <input
            id="final-price"
            type="number"
            min="0"
            step="0.5"
            inputMode="decimal"
            autoFocus
            value={price}
            onChange={(e) => setPrice(e.target.value)}
          />
          <span className="hint">Counts towards your stats. You can reopen it later if the deal falls through.</span>
        </div>
        <div className="form-actions">
          <button type="button" className="btn btn-ghost" onClick={() => onDone()}>
            Cancel
          </button>
          <button type="submit" className="btn btn-primary" disabled={busy}>
            {selling ? "Mark as sold" : "Mark as bought"}
          </button>
        </div>
      </form>
    </Modal>
  );
}

function DeleteDialog({ listing, onDone }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  if (!listing) return <Modal open={false} onClose={() => onDone()} title="" />;

  async function remove() {
    setBusy(true);
    try {
      await api.delete(`/listings/${listing.id}/`);
      onDone(`“${listing.title}” deleted.`);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal open onClose={() => onDone()} title="Delete this book?">
      <p dir="auto">
        <strong>{listing.title}</strong> and its photos will be deleted for good. This can't be undone.
      </p>
      {listing.status !== "ACTIVE" && (
        <p className="muted">It also won't count in your stats anymore.</p>
      )}
      {error && <p className="form-error">{error}</p>}
      <div className="form-actions">
        <button type="button" className="btn btn-ghost" onClick={() => onDone()}>
          Keep it
        </button>
        <button type="button" className="btn btn-danger" onClick={remove} disabled={busy}>
          Delete
        </button>
      </div>
    </Modal>
  );
}
