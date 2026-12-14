import { Link } from "react-router-dom";
import { mediaUrl } from "../api/client";
import { formatPrice } from "../lib/labels";
import Mascot from "./Mascot";

/** A book (or bundle) on a shelf: cover photo, price sticker, title, author. */
export default function ListingCard({ listing, showPrice = true }) {
  return (
    <Link to={`/listings/${listing.id}`} className="book-card">
      <div className="cover">
        {listing.cover_photo ? (
          <img src={mediaUrl(listing.cover_photo)} alt="" loading="lazy" />
        ) : (
          <div className="no-photo">
            <Mascot size={70} />
          </div>
        )}
        {listing.is_bundle && <span className="tag tag-bundle">Bundle of {listing.book_count}</span>}
      </div>
      {showPrice && <span className="sticker">{formatPrice(listing.price)}</span>}
      <p className="title" dir="auto">
        {listing.title}
      </p>
      <p className="author" dir="auto">
        {listing.author}
      </p>
    </Link>
  );
}
