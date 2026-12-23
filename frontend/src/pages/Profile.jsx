import { useCallback, useEffect, useRef, useState } from "react";
import MorphSelect from "../components/MorphSelect";
import { Link, useLocation, useSearchParams } from "react-router-dom";
import api, { errorMessage } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import EmptyState from "../components/EmptyState";
import BookCover, { coverOf } from "../components/BookCover";
import Modal from "../components/Modal";
import PixelTabs from "../components/PixelTabs";
import Pagination from "../components/Pagination";
import { GenderSetting } from "../components/GenderSetting";
import PickupCities from "../components/PickupCities";
import { BlockedReaders } from "../components/Safety";
import Spinner from "../components/Spinner";
import { fillFrom } from "../lib/originFill";
import { conditionLabel, formatDate, formatPrice, languageLabel } from "../lib/labels";
import { LIBRARY_SORTS } from "./UserProfile";
import profilePic from "../assets/profile-pic.png";
import "../styles/profile.css";
import { N_, translate as t } from "../i18n";

/** My profile: stats, Selling library and Wishlist (Buying library) with all the management actions. */
export default function Profile() {
  const { user, logout } = useAuth();
  const [params, setParams] = useSearchParams();
  const [stats, setStats] = useState(null);
  const [books, setBooks] = useState(null);
  const [closing, setClosing] = useState(null); // listing being marked Sold/Bought
  const [deleting, setDeleting] = useState(null);
  const { state } = useLocation(); // { toast } after a draft was published or saved
  const [toast, setToast] = useState(state?.toast || "");

  const library = params.get("library") === "BUY" ? "BUY" : "SELL";
  const drafts = library === "SELL" && params.get("show") === "DRAFT"; // drafts are Selling books with their own tab
  const chosen = params.get("show") || "ACTIVE"; // ACTIVE | CLOSED | HIDDEN (removed by a moderator)
  const show = chosen === "DRAFT" && !drafts ? "ACTIVE" : chosen;
  const ordering = params.get("ordering") || "newest";
  const page = Number(params.get("page") || 1);
  const closedStatus = library === "SELL" ? "SOLD" : "BOUGHT";

  const lastAsked = useRef(0); // only the answer to the newest request is shown

  const loadStats = useCallback(() => api.get("/profile/stats/").then((res) => setStats(res.data)), []);
  const loadBooks = useCallback(() => {
    const asked = ++lastAsked.current;
    setBooks(null);
    return api
      .get("/listings/", { params: { library, ordering, page, status: show === "CLOSED" ? closedStatus : show } })
      .then((res) => asked === lastAsked.current && setBooks(res.data))
      .catch((err) => {
        if (asked !== lastAsked.current) return; // another tab or sort was chosen meanwhile
        if (err.response?.status === 404 && page !== 1)
          setPage(1); // a page that no longer exists
        else setBooks({ count: 0, results: [] });
      });
    // eslint-disable-next-line react-hooks/exhaustive-deps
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
  function setPage(p) {
    setParams({ library, show, ordering, ...(p > 1 ? { page: p } : {}) }, { replace: true });
  }
  /** After a book left this list (sold, reopened, deleted). It was the last one on its page: go to the page before. */
  function refresh() {
    loadStats();
    if (page > 1 && books?.results.length === 1) setPage(page - 1);
    else loadBooks();
  }

  async function reopen(listing) {
    try {
      await api.post(`/listings/${listing.id}/reopen/`);
      setToast(t("“{title}” is active again.", { title: listing.title }));
      refresh();
    } catch (err) {
      setToast(errorMessage(err));
    }
  }

  return (
    <div className="page">
      <header className="profile-head">
        <img src={profilePic} alt="" className="profile-pic" />
        <div className="profile-id">
          <h1 dir="auto">{user.display_name}</h1>
          <Link
            to="/profile/stats"
            className="btn btn-small explore-btn origin-fill fill-green"
            onPointerEnter={fillFrom}
            onPointerDown={fillFrom}
          >
            {t("Explore My Stats")}
          </Link>
        </div>
        <button type="button" className="btn btn-small profile-logout" onClick={logout}>
          {t("Log out")}
        </button>
      </header>

      <PickupCities />
      <GenderSetting />
      <BlockedReaders />

      <div className="library-bar">
        <PixelTabs
          label={t("Libraries")}
          value={drafts ? "DRAFT" : library}
          onChange={(v) =>
            set(v === "DRAFT" ? { library: "SELL", show: v } : { library: v, show: drafts ? "ACTIVE" : show })
          }
          tabs={[
            { value: "SELL", label: t("Selling library"), count: stats?.active_selling },
            { value: "BUY", label: t("Wishlist"), count: stats?.active_wishlist },
            { value: "DRAFT", label: t("Drafts"), count: stats?.drafts },
          ]}
        />
        <div className="library-tools">
          {!drafts && (
            <>
              <label htmlFor="show" className="visually-hidden">
                {t("Show")}
              </label>
              <MorphSelect
                id="show"
                value={show}
                options={[
                  ["ACTIVE", library === "SELL" ? t("For sale") : t("Still wanted")],
                  ["CLOSED", library === "SELL" ? t("Sold") : t("Bought")],
                  ["HIDDEN", t("Removed by a moderator")],
                ]}
                onChange={(v) => set({ show: v })}
              />
            </>
          )}
          <label htmlFor="my-sort" className="visually-hidden">
            {t("Sort")}
          </label>
          <MorphSelect
            id="my-sort"
            value={ordering}
            options={LIBRARY_SORTS.map(([value, label]) => [value, t(label)])}
            onChange={(v) => set({ ordering: v })}
          />
          {library === "SELL" && (
            <Link
              to="/profile/shelf"
              className="btn btn-orange origin-fill"
              onPointerEnter={fillFrom}
              onPointerDown={fillFrom}
            >
              {t("Add a bookshelf")}
            </Link>
          )}
          {!drafts && (
            <Link
              to={`/profile/add?library=${library}`}
              className="btn btn-primary origin-fill"
              onPointerEnter={fillFrom}
              onPointerDown={fillFrom}
            >
              {library === "SELL" ? t("Add a book to sell") : t("Add to wishlist")}
            </Link>
          )}
        </div>
      </div>

      {drafts && (
        <p className="muted">
          {t("Only you can see drafts. A draft isn't for sale: it still needs a photo, a price and other details.")}
        </p>
      )}

      {!books ? (
        <Spinner />
      ) : books.results.length === 0 ? (
        <EmptyState
          title={
            show === "HIDDEN"
              ? t("Nothing was removed")
              : drafts
                ? t("You have no drafts")
                : show === "CLOSED"
                  ? library === "SELL"
                    ? t("Nothing sold yet")
                    : t("Nothing bought yet")
                  : library === "SELL"
                    ? t("Your selling library is empty")
                    : t("Your wishlist is empty")
          }
        >
          {show === "ACTIVE" && (
            <>
              <p className="muted">
                {library === "SELL"
                  ? t("Put up the books that collect dust at home.")
                  : t("Add the books you're looking for. When you trade, we match them with other readers' shelves.")}
              </p>
              <Link
                to={`/profile/add?library=${library}`}
                className="btn btn-primary origin-fill"
                onPointerEnter={fillFrom}
                onPointerDown={fillFrom}
              >
                {library === "SELL" ? t("Add a book to sell") : t("Add to wishlist")}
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
                ordering={ordering}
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

function MyBookRow({ listing, ordering, onClose, onReopen, onDelete }) {
  const active = listing.status === "ACTIVE";
  const draft = listing.status === "DRAFT";
  const cover = coverOf(listing);
  return (
    <li className={`my-book ${active ? "" : "closed"}`}>
      <Link to={`/listings/${listing.id}`} className="my-book-cover" tabIndex={-1} aria-hidden="true">
        <BookCover src={cover} size={50} />
      </Link>
      <div className="my-book-info">
        <Link to={`/listings/${listing.id}`} className="my-book-title" dir="auto">
          {listing.title}
        </Link>
        <span className="muted" dir="auto">
          {listing.author || (draft && t("Author not known"))}
        </span>
        <span className="my-book-meta">
          {listing.is_bundle && (
            <span className="tag tag-bundle">{t("Bundle of {count}", { count: listing.book_count })}</span>
          )}
          {listing.condition && <span className="tag">{conditionLabel(listing.condition)}</span>}
          {draft && listing.language && <span className="tag">{languageLabel(listing.language)}</span>}
          {listing.library === "BUY" &&
            [listing, ...listing.translations].map((b) => (
              <span key={b.language} className="tag">
                {languageLabel(b.language)}
              </span>
            ))}
          {listing.status === "HIDDEN" && <span className="tag tag-closed">{t("Removed by a moderator")}</span>}
          {(listing.status === "SOLD" || listing.status === "BOUGHT") && (
            <span className="tag tag-closed">
              {t(listing.status === "SOLD" ? N_("Sold for {price} on {date}") : N_("Bought for {price} on {date}"), {
                price: formatPrice(listing.final_price),
                date: formatDate(listing.closed_at),
              })}
            </span>
          )}
        </span>
      </div>
      {listing.price != null ? (
        <span className="price">{formatPrice(listing.price)}</span>
      ) : (
        <span aria-hidden="true" />
      )}
      <div className="my-book-actions">
        {active ? (
          <>
            <button
              type="button"
              className="btn btn-small btn-green origin-fill fill-green"
              onPointerEnter={fillFrom}
              onPointerDown={fillFrom}
              onClick={onClose}
            >
              {listing.library === "SELL" ? t("Sold") : t("Bought")}
            </button>
            <Link
              to={`/listings/${listing.id}/edit`}
              className="btn btn-small origin-fill fill-green"
              onPointerEnter={fillFrom}
              onPointerDown={fillFrom}
            >
              {t("Edit")}
            </Link>
          </>
        ) : (
          listing.status !== "HIDDEN" &&
          !draft && (
            <button type="button" className="btn btn-small" onClick={onReopen}>
              {t("Reopen")}
            </button>
          )
        )}
        {draft && (
          <Link
            to={`/listings/${listing.id}/edit`}
            state={{ ordering }}
            className="btn btn-small origin-fill fill-green"
            onPointerEnter={fillFrom}
            onPointerDown={fillFrom}
          >
            {t("Edit")}
          </Link>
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

function CloseDialog({ listing, onDone }) {
  const [price, setPrice] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (listing) {
      setPrice(listing.price != null ? String(Number(listing.price)) : "");
      setError("");
    }
  }, [listing]);
  if (!listing) return <Modal open={false} onClose={() => onDone()} title="" />;
  const selling = listing.library === "SELL";

  async function submit(e) {
    e.preventDefault();
    if (price === "" || Number(price) < 0) return setError(t("Enter the final price (0 or more)."));
    setBusy(true);
    try {
      await api.post(`/listings/${listing.id}/close/`, { final_price: price });
      onDone(
        t(selling ? N_("“{title}” marked as sold.") : N_("“{title}” marked as bought."), { title: listing.title }),
      );
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal open onClose={() => onDone()} title={selling ? t("Mark as sold") : t("Mark as bought")}>
      <form onSubmit={submit}>
        <p dir="auto">
          <strong>{listing.title}</strong>
          {listing.is_bundle && ` ${t("(bundle of {count})", { count: listing.book_count })}`}
        </p>
        {error && <p className="form-error">{error}</p>}
        <div className="field">
          <label htmlFor="final-price">{selling ? t("Final selling price (₪)") : t("Price you paid (₪)")}</label>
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
          <span className="hint">
            {t("Counts towards your stats. You can reopen it later if the deal falls through.")}
          </span>
        </div>
        <div className="form-actions">
          <button type="button" className="btn btn-ghost" onClick={() => onDone()}>
            {t("Cancel")}
          </button>
          <button type="submit" className="btn btn-primary" disabled={busy}>
            {selling ? t("Mark as sold") : t("Mark as bought")}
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
      onDone(t("“{title}” deleted.", { title: listing.title }));
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal open onClose={() => onDone()} title={t("Delete this book?")}>
      <p>
        <strong>
          <bdi>{listing.title}</bdi>
        </strong>{" "}
        {t("and its photos will be deleted for good. This can't be undone.")}
      </p>
      {(listing.status === "SOLD" || listing.status === "BOUGHT") && (
        <p className="muted">{t("It also won't count in your stats anymore.")}</p>
      )}
      {error && <p className="form-error">{error}</p>}
      <div className="form-actions">
        <button type="button" className="btn btn-ghost" onClick={() => onDone()}>
          {t("Keep it")}
        </button>
        <button
          type="button"
          className="btn btn-danger origin-fill fill-red"
          onPointerEnter={fillFrom}
          onPointerDown={fillFrom}
          onClick={remove}
          disabled={busy}
        >
          {t("Delete")}
        </button>
      </div>
    </Modal>
  );
}
