import { useEffect, useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import api, { errorMessage } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import BookCover from "../components/BookCover";
import PhotoSlideshow from "../components/PhotoSlideshow";
import { ReportDialog, SafetyTips } from "../components/Safety";
import Spinner from "../components/Spinner";
import NotFound from "./NotFound";
import { conditionLabel, formatDate, formatPrice, genreLabel, languageLabel } from "../lib/labels";
import "../styles/listing.css";
import { fillFrom } from "../lib/originFill";
import { translate as t } from "../i18n";

export default function ListingDetail() {
  const { id } = useParams();
  const { user } = useAuth(); // null = a visitor: the server doesn't say who the seller is
  const { pathname: from } = useLocation();
  const navigate = useNavigate();
  const [listing, setListing] = useState(null);
  const [missing, setMissing] = useState(false);
  const [photo, setPhoto] = useState(0);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [reporting, setReporting] = useState(false);

  useEffect(() => {
    setListing(null);
    setMissing(false);
    setPhoto(0);
    api
      .get(`/listings/${id}/`)
      .then((res) => setListing(res.data))
      .catch(() => setMissing(true));
  }, [id]);

  if (missing) return <NotFound />;
  if (!listing) return <Spinner />;

  const mine = Boolean(user) && listing.owner.id === user.id;
  const wishlist = listing.library === "BUY";
  const photos = listing.photos;

  async function messageSeller() {
    setBusy(true);
    setError("");
    try {
      const res = await api.post("/conversations/", { listing_id: listing.id });
      navigate(`/messages/${res.data.id}`);
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  }

  return (
    <div className="page listing">
      <div className="listing-gallery">
        {photos.length ? (
          <PhotoSlideshow
            photos={photos}
            index={Math.min(photo, photos.length - 1)}
            onChange={setPhoto}
            title={listing.title}
          />
        ) : (
          <div className="listing-photo">
            <BookCover
              src={listing.cover_shown || listing.cover_url}
              size={120}
              alt={t("Cover of {title}", { title: listing.title })}
              loading="eager"
            />
            {listing.cover_url && <p className="cover-credit muted">{t("Cover: Open Library")}</p>}
          </div>
        )}
      </div>

      <div className="listing-info">
        <div className="listing-title-row">
          <div>
            {listing.is_bundle && (
              <span className="tag tag-bundle">{t("Bundle of {count} books", { count: listing.book_count })}</span>
            )}
            <h1 dir="auto">{listing.title}</h1>
            <p className="listing-author" dir="auto">
              {t("by {author}", { author: listing.author })}
            </p>
          </div>
          {listing.price != null && (
            <span className="price price-big" aria-label={t("Price {price}", { price: formatPrice(listing.price) })}>
              {formatPrice(listing.price)}
            </span>
          )}
        </div>

        {wishlist && (
          <p className="wish-note">
            {mine
              ? t("This book is on your wishlist.")
              : t("This book is on {name}'s wishlist.", { name: listing.owner.display_name })}
          </p>
        )}

        <dl className="facts">
          {listing.condition && (
            <div>
              <dt>{t("Condition")}</dt>
              <dd>{conditionLabel(listing.condition)}</dd>
            </div>
          )}
          <div>
            <dt>{listing.translations.length ? t("Languages") : t("Language")}</dt>
            <dd>{[listing, ...listing.translations].map((b) => languageLabel(b.language)).join(", ")}</dd>
          </div>
          <div>
            <dt>{t("Genres")}</dt>
            <dd>{listing.genre_names.map(genreLabel).join(", ")}</dd>
          </div>
          {listing.isbn && (
            <div>
              <dt>{t("ISBN")}</dt>
              <dd>{listing.isbn}</dd>
            </div>
          )}
        </dl>

        {listing.translations.some((b) => b.title) && (
          <ul className="wish-titles">
            {listing.translations
              .filter((b) => b.title)
              .map((b) => (
                <li key={b.language}>
                  <span className="muted">{t("Title ({language})", { language: languageLabel(b.language) })}</span>{" "}
                  <bdi>{b.title}</bdi>
                  {b.author && <span className="muted"> {t("by {author}", { author: b.author })}</span>}
                </li>
              ))}
          </ul>
        )}

        {listing.is_bundle && (
          <div className="bundle-contents">
            <h2>{t("Books in this bundle")}</h2>
            <p className="muted">{wishlist ? t("Wanted as a complete set.") : t("Sold together only.")}</p>
            <ol>
              {listing.bundle_items.map((b) => (
                <li key={b.id}>
                  <bdi>{b.title}</bdi>
                  {b.author && <span className="muted"> {t("by {author}", { author: b.author })}</span>}
                </li>
              ))}
            </ol>
          </div>
        )}

        {listing.details && (
          <div className="listing-details">
            <h2>{t("Details")}</h2>
            <p dir="auto">{listing.details}</p>
          </div>
        )}

        <div className="seller-row">
          <p>
            {!user ? (
              t("For sale")
            ) : mine ? (
              <Link to="/profile">{wishlist ? t("You're looking for this book") : t("You're selling this book")}</Link>
            ) : (
              <>
                {wishlist ? t("Wished for by") : t("Sold by")}{" "}
                <Link to={`/users/${listing.owner.id}`}>{listing.owner.display_name}</Link>
              </>
            )}
            <span className="muted"> · {formatDate(listing.created_at)}</span>
          </p>
          {!wishlist && listing.owner.pickup_cities?.length > 0 && (
            <p className="pickup-line">
              <strong>{t("Pickup:")}</strong> <span dir="auto">{listing.owner.pickup_cities.join(", ")}</span>
            </p>
          )}
          {error && <p className="form-error">{error}</p>}
          {!user ? (
            <>
              <Link
                to="/"
                state={{ from }}
                className="btn btn-primary origin-fill"
                onPointerEnter={fillFrom}
                onPointerDown={fillFrom}
              >
                {t("Log in to message the seller")}
              </Link>
              <p className="muted visitor-note">
                {t("New here?")}{" "}
                <Link to="/" state={{ from, mode: "signup" }}>
                  {t("Create a free account")}
                </Link>
              </p>
            </>
          ) : mine ? (
            <div className="owner-actions">
              {listing.status === "ACTIVE" ? (
                <Link to={`/listings/${listing.id}/edit`} className="btn">
                  {t("Edit")}
                </Link>
              ) : (
                <p className="tag tag-closed">
                  {listing.status === "HIDDEN"
                    ? t("Removed by a moderator")
                    : listing.status === "SOLD"
                      ? t("Sold for {price}", { price: formatPrice(listing.final_price) })
                      : t("Bought for {price}", { price: formatPrice(listing.final_price) })}
                </p>
              )}
              <Link to={`/profile?library=${listing.library}`} className="btn btn-ghost">
                {listing.library === "SELL" ? t("Your selling library") : t("Your wishlist")}
              </Link>
            </div>
          ) : (
            !wishlist && (
              <button
                type="button"
                className="btn btn-primary origin-fill"
                onPointerEnter={fillFrom}
                onPointerDown={fillFrom}
                onClick={messageSeller}
                disabled={busy}
              >
                {busy ? t("Opening chat…") : t("Message {name}", { name: listing.owner.display_name })}
              </button>
            )
          )}
          {user && !mine && (
            <>
              {!wishlist && <SafetyTips />}
              <button type="button" className="text-button" onClick={() => setReporting(true)}>
                {t("Report this book")}
              </button>
              <ReportDialog
                target={reporting ? { kind: "LISTING", id: listing.id } : null}
                onClose={() => setReporting(false)}
              />
            </>
          )}
        </div>
      </div>
    </div>
  );
}
