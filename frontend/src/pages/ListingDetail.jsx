import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import api, { errorMessage, mediaUrl } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import BookCover from "../components/BookCover";
import Spinner from "../components/Spinner";
import NotFound from "./NotFound";
import { conditionLabel, formatDate, formatPrice, languageLabel } from "../lib/labels";
import "../styles/listing.css";

export default function ListingDetail() {
  const { id } = useParams();
  const { user } = useAuth();
  const navigate = useNavigate();
  const [listing, setListing] = useState(null);
  const [missing, setMissing] = useState(false);
  const [photo, setPhoto] = useState(0);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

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

  const mine = listing.owner.id === user.id;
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
        <div className="listing-photo">
          {photos.length ? (
            <img src={mediaUrl(photos[photo].image)} alt={`Photo ${photo + 1} of ${listing.title}`} />
          ) : (
            <BookCover src={listing.cover_url} size={120} alt={`Cover of ${listing.title}`} loading="eager" />
          )}
          {!photos.length && listing.cover_url && <p className="cover-credit muted">Cover: Open Library</p>}
        </div>
        {photos.length > 1 && (
          <div className="listing-thumbs" role="group" aria-label="Photos">
            {photos.map((p, i) => (
              <button
                key={p.id}
                type="button"
                className={i === photo ? "active" : ""}
                aria-label={`Show photo ${i + 1}`}
                aria-pressed={i === photo}
                onClick={() => setPhoto(i)}
              >
                <img src={mediaUrl(p.image)} alt="" />
              </button>
            ))}
          </div>
        )}
      </div>

      <div className="listing-info">
        <div className="listing-title-row">
          <div>
            {listing.is_bundle && <span className="tag tag-bundle">Bundle of {listing.book_count} books</span>}
            <h1 dir="auto">{listing.title}</h1>
            <p className="listing-author" dir="auto">
              by {listing.author}
            </p>
          </div>
          {listing.price != null && (
            <span className="sticker sticker-big" aria-label={`Price ${formatPrice(listing.price)}`}>
              {formatPrice(listing.price)}
            </span>
          )}
        </div>

        {wishlist && (
          <p className="wish-note">
            This book is on {mine ? "your" : `${listing.owner.display_name}'s`} wishlist
            {!mine && listing.price != null && ` — they'd pay up to ${formatPrice(listing.price)}`}.
          </p>
        )}

        <dl className="facts">
          {listing.condition && (
            <div>
              <dt>Condition</dt>
              <dd>{conditionLabel(listing.condition)}</dd>
            </div>
          )}
          <div>
            <dt>Language</dt>
            <dd>{languageLabel(listing.language)}</dd>
          </div>
          <div>
            <dt>Genres</dt>
            <dd>{listing.genre_names.join(", ")}</dd>
          </div>
          {listing.isbn && (
            <div>
              <dt>ISBN</dt>
              <dd>{listing.isbn}</dd>
            </div>
          )}
        </dl>

        {listing.is_bundle && (
          <div className="bundle-contents">
            <h2>Books in this bundle</h2>
            <p className="muted">{wishlist ? "Wanted as a complete set." : "Sold together only."}</p>
            <ol>
              {listing.bundle_items.map((b) => (
                <li key={b.id} dir="auto">
                  {b.title}
                  {b.author && <span className="muted"> by {b.author}</span>}
                </li>
              ))}
            </ol>
          </div>
        )}

        {listing.details && (
          <div className="listing-details">
            <h2>Details</h2>
            <p dir="auto">{listing.details}</p>
          </div>
        )}

        <div className="seller-row">
          <p>
            {wishlist ? "Wished for by " : "Sold by "}
            <Link to={mine ? "/profile" : `/users/${listing.owner.id}`}>
              {mine ? "you" : listing.owner.display_name}
            </Link>
            <span className="muted"> on {formatDate(listing.created_at)}</span>
          </p>
          {!wishlist && listing.owner.pickup_cities?.length > 0 && (
            <p className="pickup-line">
              <strong>Pickup:</strong> <span dir="auto">{listing.owner.pickup_cities.join(", ")}</span>
            </p>
          )}
          {error && <p className="form-error">{error}</p>}
          {mine ? (
            <div className="owner-actions">
              {listing.status === "ACTIVE" ? (
                <Link to={`/listings/${listing.id}/edit`} className="btn">
                  Edit
                </Link>
              ) : (
                <p className="tag tag-closed">
                  {listing.status === "SOLD" ? "Sold" : "Bought"} for {formatPrice(listing.final_price)}
                </p>
              )}
              <Link to={`/profile?library=${listing.library}`} className="btn btn-ghost">
                Your {listing.library === "SELL" ? "selling library" : "wishlist"}
              </Link>
            </div>
          ) : (
            !wishlist && (
              <button type="button" className="btn btn-primary" onClick={messageSeller} disabled={busy}>
                {busy ? "Opening chat…" : `Message ${listing.owner.display_name}`}
              </button>
            )
          )}
        </div>
      </div>
    </div>
  );
}
