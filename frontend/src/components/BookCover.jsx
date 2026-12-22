import { useState } from "react";
import { mediaUrl } from "../api/client";
import Mascot from "./Mascot";

/**
 * A book's cover: the seller's photo, or (wishlist books) the Open Library cover, or the mascot when there is
 * neither — also when the image fails to load (e.g. Open Library has no cover for that ISBN).
 */
export default function BookCover({ src, size = 70, alt = "", loading = "lazy", className = "" }) {
  const [failed, setFailed] = useState(false);
  if (!src || failed) {
    return (
      <div className={`no-photo ${className}`}>
        <Mascot size={size} />
      </div>
    );
  }
  return <img src={mediaUrl(src)} alt={alt} loading={loading} className={className} onError={() => setFailed(true)} />;
}

/** The cover of a full listing object (photos[], else the Open Library cover: cover_shown loads faster on the live site). */
export function coverOf(listing) {
  return listing?.photos?.[0]?.image || listing?.cover_shown || listing?.cover_url || null;
}
