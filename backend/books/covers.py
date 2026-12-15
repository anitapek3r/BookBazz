"""
Book covers for the wishlist (Buying library) from the free Open Library Covers API — no key needed.

The wishlist form lets you choose a cover: search_covers(title, author) lists the editions' covers and the user
picks one (saved as Listing.cover_url). If they pick none, find_cover_url() fills in the best match on save.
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
COVER_HOST = "https://covers.openlibrary.org/"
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


MAX_CHOICES = 12


def search_covers(title: str, author: str = "") -> list[dict]:
    """Covers to choose from: [{"cover_url", "thumb_url", "title", "author", "year"}], one per book found."""
    title, author = " ".join(title.split()), " ".join(author.split())
    if len(title) < 2:
        return []
    key = "covers:" + hashlib.sha1(f"{title}|{author}".lower().encode()).hexdigest()
    cached = cache.get(key)
    if cached is not None:
        return cached
    params = {"title": title, "fields": "cover_i,title,author_name,first_publish_year", "limit": 40}
    if author:
        params["author"] = author
    docs = _get_json(f"{SEARCH_URL}?{urllib.parse.urlencode(params)}").get("docs") or []  # LookupUnavailable -> view
    results, seen = [], set()
    for doc in docs:
        cover_id = doc.get("cover_i")
        if not cover_id or cover_id in seen:
            continue
        seen.add(cover_id)
        results.append(
            {
                "cover_url": COVER_URL.format(cover_id=cover_id),
                "thumb_url": COVER_URL.format(cover_id=cover_id).replace("-L.jpg", "-M.jpg"),
                "title": doc.get("title", ""),
                "author": ", ".join(doc.get("author_name", [])[:2]),
                "year": doc.get("first_publish_year"),
            }
        )
        if len(results) == MAX_CHOICES:
            break
    cache.set(key, results, CACHE_SECONDS)
    return results
