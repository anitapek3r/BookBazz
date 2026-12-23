"""
"Photo of a shelf" (docs/spiral/turn-1.md): one photo of a shelf or a pile of books, and the AI lists the books whose
spines it can read. Nothing is saved, not the photo and not the books. The rule numbers (R4...) are the specification's.

The answer is checked here before the page gets it: the AI can repeat a book, forget a title or invent a language.
"""

from django.conf import settings

from books.models import Listing
from books.text import search_key

from . import gemini
from .cover import NotACover, small_jpeg

MAX_SIDE = 2048  # R4: a spine is much smaller in the picture than a cover
MAX_BOOKS = 40  # R5
MAX_TITLE, MAX_AUTHOR = 200, 120  # as long as a listing's can be

PROMPT = f"""This is a photo of books on a shelf or in a pile. List the books whose spine or cover you can read.
- Go from left to right, shelf by shelf from the top. In a pile, go from top to bottom. At most {MAX_BOOKS} books.
- Spines can be turned sideways or upside down. Read each one in its own language and script; don't translate.
- title: the book's title. Not the author, the publisher or the series.
- author: the author's name as printed, or "" if you can't read it.
- Write titles and names with normal capital letters, also when they are printed in capitals: "A Game of Thrones", not
  "A GAME OF THRONES".
- language: the language of the text on the spine: EN, HE, RU, or OTHER.
Only list what you can really read in the photo. Never guess a book from its colours or from the books next to it, and
never complete a title you can only read a small part of: leave that book out.
If there are no books, or none can be read, answer with an empty list."""

SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "books": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "title": {"type": "STRING"},
                    "author": {"type": "STRING"},
                    "language": {"type": "STRING", "enum": ["EN", "HE", "RU", "OTHER"]},
                },
                "required": ["title", "author", "language"],
            },
        }
    },
    "required": ["books"],
}


class NoBooks(Exception):
    """Not a picture, or no book in it could be read."""


def read_shelf(file) -> list[dict]:
    """-> [{"title", "author", "language"}], at least one. Raises NoBooks / gemini.AIUnavailable."""
    try:
        picture = small_jpeg(file, MAX_SIDE)
    except NotACover as exc:
        raise NoBooks from exc
    reply = gemini.generate(
        [{"role": "user", "parts": [gemini.image_part(picture), {"text": PROMPT}]}],
        temperature=0,
        max_output_tokens=6000,
        json_schema=SCHEMA,
        openrouter_model=settings.OPENROUTER_SHELF_MODEL,  # R14
        effort="low",  # the least this model accepts
    )
    books = clean(gemini.json_of(reply).get("books"))
    if not books:
        raise NoBooks
    return books


def clean(answer) -> list[dict]:
    """R5 and R6: only books with a title, each one once, in the AI's order, with texts and languages we can use."""
    books, seen = [], set()
    for item in answer if isinstance(answer, list) else []:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip()[:MAX_TITLE]
        author = str(item.get("author") or "").strip()[:MAX_AUTHOR]
        key = (search_key(title), search_key(author))
        if not key[0] or key in seen:
            continue
        seen.add(key)
        language = item.get("language")
        books.append(
            {"title": title, "author": author, "language": language if language in Listing.Language.values else ""}
        )
    return books[:MAX_BOOKS]
