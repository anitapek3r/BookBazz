"""
ISBN lookup for the Add Book form.

1. Open Library Books API (free, no key) — https://openlibrary.org/dev/docs/api/books
2. If Open Library doesn't know the book (common for Hebrew/Russian books) or is down: Google Books API
   (free; works without a key, GOOGLE_BOOKS_API_KEY in .env raises the daily limit) —
   https://developers.google.com/books/docs/v1/using

lookup_isbn("978-0-261-10221-7") -> {"isbn", "title", "author", "authors", "genre_ids", "genre_names",
                                      "subjects", "cover_url", "publish_date", "number_of_pages", "source"}
book_description(isbn) -> the publisher's description (Google Books, else Open Library works), used by
                          ai/details.py to write the listing's "Details" text.
"""

import json
import re
import urllib.error
import urllib.parse
import urllib.request

from django.conf import settings
from django.core.cache import cache
from django.utils.translation import gettext as _

from .models import Genre

OPEN_LIBRARY_URL = "https://openlibrary.org/api/books"
OPEN_LIBRARY_BASE = "https://openlibrary.org"
GOOGLE_BOOKS_URL = "https://www.googleapis.com/books/v1/volumes"
USER_AGENT = "BookBazz/1.0 (student project; https://github.com/anitapek3r/BookBazz)"
TIMEOUT_SECONDS = 6
CACHE_SECONDS = 60 * 60 * 24  # a book's data doesn't change; avoid calling Open Library twice

# Open Library "subjects" are free text. Map keywords found in them to our fixed genres.
GENRE_KEYWORDS = {
    "Adventure": ["adventure"],
    "Biography & Memoir": ["biography", "autobiography", "memoir"],
    "Children's": ["children", "juvenile", "picture book"],
    "Classics": ["classic"],
    "Comics & Graphic Novels": ["comic", "graphic novel"],
    "Cooking": ["cooking", "cookery", "recipes", "cookbook"],
    "Fantasy": ["fantasy", "magic", "wizard", "dragons", "elves", "middle earth"],
    "Historical Fiction": ["historical fiction"],
    "History": ["history"],
    "Horror": ["horror", "ghost", "vampire", "zombie"],
    "Humor": ["humor", "humour", "comedy"],
    "Manga": ["manga"],
    "Mystery & Thriller": ["mystery", "detective", "thriller", "crime", "suspense"],
    "Philosophy": ["philosophy"],
    "Poetry": ["poetry", "poems"],
    "Religion & Spirituality": ["religion", "spiritual", "bible", "judaism", "christianity", "islam"],
    "Romance": ["romance", "love stories"],
    "Science": ["science", "physics", "chemistry", "biology", "mathematics"],
    "Science Fiction": ["science fiction", "sci-fi", "space travel", "robots", "dystopia"],
    "Self-help": ["self-help", "self help", "personal development", "success"],
    "Textbooks & Education": ["textbook", "study and teaching", "education"],
    "Young Adult": ["young adult", "teen"],
}


class IsbnError(Exception):
    """Base class for lookup problems."""


class InvalidIsbn(IsbnError):
    pass


class IsbnNotFound(IsbnError):
    pass


class LookupUnavailable(IsbnError):
    """Open Library is down, slow or returned garbage."""


def normalize_isbn(raw: str) -> str:
    """Strip spaces/hyphens and check the ISBN-10 or ISBN-13 check digit. Raises InvalidIsbn."""
    isbn = re.sub(r"[\s-]", "", raw or "").upper()
    if re.fullmatch(r"\d{13}", isbn):
        total = sum(int(d) * (1 if i % 2 == 0 else 3) for i, d in enumerate(isbn[:12]))
        if (10 - total % 10) % 10 == int(isbn[12]):
            return isbn
    elif re.fullmatch(r"\d{9}[\dX]", isbn):
        total = sum((10 - i) * (10 if c == "X" else int(c)) for i, c in enumerate(isbn))
        if total % 11 == 0:
            return isbn
    raise InvalidIsbn(_("This is not a valid ISBN-10 or ISBN-13."))


MAX_SUGGESTED_GENRES = 3


def match_genres(subjects: list[str], limit: int = MAX_SUGGESTED_GENRES) -> list[Genre]:
    """
    Suggest our genres from Open Library's free-text subjects.
    Each genre is scored by how many subjects mention one of its keywords; the top `limit` are returned
    (popular books have dozens of subjects, so without a limit almost every genre would match).
    """
    scores = {}
    for subject in subjects:
        text = subject.lower()
        hits = set()
        # Take "science fiction" out first, so its "science" doesn't also count as the Science genre.
        if "science fiction" in text:
            hits.add("Science Fiction")
            text = text.replace("science fiction", "")
        hits.update(name for name, words in GENRE_KEYWORDS.items() if any(w in text for w in words))
        # Almost every novel has subjects like "Fantasy fiction": Fiction only when nothing more exact is said there.
        if not hits and "fiction" in text and "non-fiction" not in text and "nonfiction" not in text:
            hits.add("Fiction")
        for name in hits:
            scores[name] = scores.get(name, 0) + 1
    best = sorted(scores, key=lambda name: (-scores[name], name))[:limit]
    by_name = {g.name: g for g in Genre.objects.filter(name__in=best)}
    return [by_name[name] for name in best if name in by_name]


def _get_json(url: str):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return {}
        raise LookupUnavailable(_("The book database is not responding. Fill in the details by hand.")) from exc
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise LookupUnavailable(_("The book database is not responding. Fill in the details by hand.")) from exc


def _fetch(isbn: str) -> dict:
    """Open Library Books API, jscmd=data."""
    query = urllib.parse.urlencode({"bibkeys": f"ISBN:{isbn}", "format": "json", "jscmd": "data"})
    return _get_json(f"{OPEN_LIBRARY_URL}?{query}")


def _fetch_google(isbn: str) -> dict:
    """Google Books volumes search by ISBN; returns the first volume's volumeInfo, or {}."""
    params = {"q": f"isbn:{isbn}", "maxResults": 1}
    key = getattr(settings, "GOOGLE_BOOKS_API_KEY", "")
    if key:
        params["key"] = key
    data = _get_json(f"{GOOGLE_BOOKS_URL}?{urllib.parse.urlencode(params)}")
    items = data.get("items") or []
    return items[0].get("volumeInfo", {}) if items else {}


def _from_open_library(isbn: str, data: dict) -> dict:
    title = data.get("title", "")
    if data.get("subtitle"):
        title = f"{title}: {data['subtitle']}"
    authors = [a.get("name", "") for a in data.get("authors", []) if a.get("name")]
    subjects = [s.get("name", "") for s in data.get("subjects", []) if s.get("name")]
    cover = data.get("cover") or {}
    return _result(
        isbn,
        title,
        authors,
        subjects,
        cover_url=cover.get("large") or cover.get("medium") or cover.get("small"),
        publish_date=data.get("publish_date"),
        pages=data.get("number_of_pages"),
        source="open_library",
    )


def _from_google(isbn: str, info: dict) -> dict:
    title = info.get("title", "")
    if info.get("subtitle"):
        title = f"{title}: {info['subtitle']}"
    # Google categories look like "Fiction / Fantasy / Epic": split them into subjects for genre matching
    subjects = [part.strip() for cat in info.get("categories", []) for part in cat.split("/") if part.strip()]
    images = info.get("imageLinks") or {}
    cover = images.get("thumbnail") or images.get("smallThumbnail")
    return _result(
        isbn,
        title,
        info.get("authors", []),
        subjects,
        cover_url=cover.replace("http://", "https://") if cover else None,
        publish_date=info.get("publishedDate"),
        pages=info.get("pageCount"),
        source="google_books",
    )


def _result(isbn, title, authors, subjects, *, cover_url, publish_date, pages, source) -> dict:
    genres = match_genres(subjects)
    return {
        "isbn": isbn,
        "title": title,
        "author": ", ".join(authors),
        "authors": authors,
        "genre_ids": [g.id for g in genres],
        "genre_names": [g.name for g in genres],
        "subjects": subjects[:15],
        "cover_url": cover_url,
        "publish_date": publish_date,
        "number_of_pages": pages,
        "source": source,
    }


def lookup_isbn(raw: str) -> dict:
    """Open Library first, Google Books as the backup. Cached for a day."""
    isbn = normalize_isbn(raw)
    cache_key = f"isbn:{isbn}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    result, unavailable = None, None
    try:
        data = _fetch(isbn).get(f"ISBN:{isbn}")
        if data:
            result = _from_open_library(isbn, data)
    except LookupUnavailable as exc:
        unavailable = exc
    if result is None:
        try:
            info = _fetch_google(isbn)
            if info.get("title"):
                result = _from_google(isbn, info)
        except LookupUnavailable as exc:
            unavailable = unavailable or exc
    if result is None:
        if unavailable:
            raise unavailable
        raise IsbnNotFound(_("No book found for this ISBN. Fill in the details by hand."))
    cache.set(cache_key, result, CACHE_SECONDS)
    return result


def _open_library_description(isbn: str) -> str:
    edition = _get_json(f"{OPEN_LIBRARY_BASE}/isbn/{isbn}.json")
    texts = [edition.get("description")]
    for work in edition.get("works", [])[:1]:
        if work.get("key", "").startswith("/works/"):
            texts.append(_get_json(f"{OPEN_LIBRARY_BASE}{work['key']}.json").get("description"))
    for text in texts:
        if isinstance(text, dict):
            text = text.get("value")
        if text and text.strip():
            return text.strip()
    return ""


def book_description(raw: str) -> str:
    """The book's own description (blurb), or "" — Google Books first (usually richer), then Open Library."""
    isbn = normalize_isbn(raw)
    cache_key = f"isbn-description:{isbn}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached
    description = ""
    for source in (lambda: _fetch_google(isbn).get("description", ""), lambda: _open_library_description(isbn)):
        try:
            description = (source() or "").strip()
        except LookupUnavailable:
            continue
        if description:
            break
    cache.set(cache_key, description, CACHE_SECONDS)
    return description
