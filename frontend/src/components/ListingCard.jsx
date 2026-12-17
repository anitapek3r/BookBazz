import { Link } from "react-router-dom";
import { formatPrice } from "../lib/labels";
import BookCover from "./BookCover";
import { translate as t } from "../i18n";

/** A book (or bundle) on a shelf: cover (photo or Open Library cover), price sticker, title, author. */
export default function ListingCard({ listing, showPrice = true }) {
  return (
    <Link to={`/listings/${listing.id}`} className="book-card">
      <div className="cover">
        <BookCover src={listing.cover_photo} size={70} />
        {listing.is_bundle && (
          <span className="tag tag-bundle">{t("Bundle of {count}", { count: listing.book_count })}</span>
        )}
      </div>
      {showPrice && listing.price != null && <span className="sticker">{formatPrice(listing.price)}</span>}
      <p className="title" dir="auto">
        {listing.title}
      </p>
      <p className="author" dir="auto">
        {listing.author}
      </p>
    </Link>
  );
}
