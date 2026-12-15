"""
Book covers for the wishlist (Buying library) from the free Open Library Covers API — no key needed.
https://openlibrary.org/dev/docs/api/covers

A wishlist book is one you don't own yet, so instead of asking for a photo we find its cover:
  1. Open Library search by ISBN (if the user scanned/typed one), else by title + author -> the work's cover id
  2. the cover image URL is https://covers.openlibrary.org/b/id/<cover id>-L.jpg
Covers by id are the way Open Library asks apps to link covers (ISBN-based cover URLs are rate limited).
Lookups are cached for a day; if Open Library is down or has no cover we store "" and the site shows the mascot.
"""

import hashlib
import urllib.parse

from django.core.cache import cache

from .isbn import LookupUnavailable, _get_json

SEARCH_URL = "https://openlibrary.org/search.json"
COVER_URL = "https://covers.openlibrary.org/b/id/{cover_id}-L.jpg"
CACHE_SECONDS = 60 * 60 * 24


def _search_cover_id(params: dict) -> int | None:
    query = urllib.parse.urlencode({**params, "fields": "cover_i", "limit": 1})
    docs = _get_json(f"{SEARCH_URL}?{query}").get("docs") or []
    return docs[0].get("cover_i") if docs else None


def find_cover_url(isbn: str = "", title: str = "", author: str = "") -> str:
    """A cover image URL for the book, or "" if Open Library has none (or can't be reached)."""
    title, author = " ".join(title.split()), " ".join(author.split())
    key = "cover:" + hashlib.sha1("|".join((isbn, title, author)).lower().encode()).hexdigest()
    cached = cache.get(key)
    if cached is not None:
        return cached
    searches = []
    if isbn:
        searches.append({"isbn": isbn})
    if title:
        searches.append({"title": title, "author": author} if author else {"title": title})
    url = ""
    try:
        for params in searches:
            cover_id = _search_cover_id(params)
            if cover_id:
                url = COVER_URL.format(cover_id=cover_id)
                break
    except LookupUnavailable:
        return ""  # don't cache a failure: try again next time the listing is saved
    cache.set(key, url, CACHE_SECONDS)
    return url
