"""
ISBN lookup through the free Open Library Books API (no API key needed).
https://openlibrary.org/dev/docs/api/books

lookup_isbn("978-0-261-10221-7") -> {"isbn", "title", "author", "authors", "genre_ids", "genre_names",
                                      "subjects", "cover_url", "publish_date", "number_of_pages"}
"""

import json
import re
import urllib.error
import urllib.parse
import urllib.request

from django.core.cache import cache

from .models import Genre

OPEN_LIBRARY_URL = "https://openlibrary.org/api/books"
USER_AGENT = "BookBazz/1.0 (student project; https://github.com/anitapek3r/BookBazz)"
TIMEOUT_SECONDS = 6
CACHE_SECONDS = 60 * 60 * 24  # a book's data doesn't change; avoid calling Open Library twice

# Open Library "subjects" are free text. Map keywords found in them to our fixed genres.
GENRE_KEYWORDS = {
    "Adventure": ["adventure"],
    "Biography & Memoir": ["biography", "autobiography", "memoir"],
    "Children's": ["children", "juvenile", "picture book"],
    "Classics": ["classic"],
    "Comics & Graphic Novels": ["comic", "graphic novel", "manga"],
    "Cooking": ["cooking", "cookery", "recipes", "cookbook"],
    "Fantasy": ["fantasy", "magic", "wizard", "dragons", "elves", "middle earth"],
    "Historical Fiction": ["historical fiction"],
    "History": ["history"],
    "Horror": ["horror", "ghost", "vampire", "zombie"],
    "Humor": ["humor", "humour", "comedy"],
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
    raise InvalidIsbn("This is not a valid ISBN-10 or ISBN-13.")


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
        for name in hits:
            scores[name] = scores.get(name, 0) + 1
    best = sorted(scores, key=lambda name: (-scores[name], name))[:limit]
    by_name = {g.name: g for g in Genre.objects.filter(name__in=best)}
    return [by_name[name] for name in best if name in by_name]


def _fetch(isbn: str) -> dict:
    query = urllib.parse.urlencode({"bibkeys": f"ISBN:{isbn}", "format": "json", "jscmd": "data"})
    request = urllib.request.Request(f"{OPEN_LIBRARY_URL}?{query}", headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise LookupUnavailable("The book database is not responding. Fill in the details by hand.") from exc


def lookup_isbn(raw: str) -> dict:
    isbn = normalize_isbn(raw)
    cache_key = f"isbn:{isbn}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    data = _fetch(isbn).get(f"ISBN:{isbn}")
    if not data:
        raise IsbnNotFound("No book found for this ISBN. Fill in the details by hand.")

    title = data.get("title", "")
    if data.get("subtitle"):
        title = f"{title}: {data['subtitle']}"
    authors = [a.get("name", "") for a in data.get("authors", []) if a.get("name")]
    subjects = [s.get("name", "") for s in data.get("subjects", []) if s.get("name")]
    genres = match_genres(subjects)
    cover = data.get("cover") or {}

    result = {
        "isbn": isbn,
        "title": title,
        "author": ", ".join(authors),
        "authors": authors,
        "genre_ids": [g.id for g in genres],
        "genre_names": [g.name for g in genres],
        "subjects": subjects[:15],
        "cover_url": cover.get("large") or cover.get("medium") or cover.get("small"),
        "publish_date": data.get("publish_date"),
        "number_of_pages": data.get("number_of_pages"),
    }
    cache.set(cache_key, result, CACHE_SECONDS)
    return result
