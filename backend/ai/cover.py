"""
"Read the cover from a photo" in the Add Book form: the seller photographs the front cover, Gemini reads the title,
author and language from it and guesses the genres. Useful for books with no barcode (old books, many Hebrew ones).

Only the picture goes to Gemini, made smaller first (at most 1024 px, JPEG) so it is quick and light on the free
quota. The answer is checked here: genres must be ours, the language one of ours. Nothing is saved; the form is only
filled in and the seller checks it. Without AI there is no fallback (reading a picture needs it): 503.
"""

import io

from PIL import Image, ImageOps, UnidentifiedImageError

from books.models import Genre, Listing

from . import gemini

MAX_SIDE = 1024
MAX_GENRES = 3

PROMPT = """This is a photo of a book's front cover (sometimes the spine or back). Read what is printed on it.
- title: the book's title exactly as printed, in its own language and script. Leave out subtitles like "A novel".
- series: the series name if the cover shows one (e.g. "Harry Potter"), else "".
- author: the author's name as printed, else "".
- language: the language the book is written in: EN, HE, RU, or OTHER.
- genres: 1 to 3 genres from this list that fit the book: {genres}. Use your knowledge of the book if you know it.
- found: false if this is not a book cover or nothing can be read.
Never invent a title that is not on the cover."""

SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "found": {"type": "BOOLEAN"},
        "title": {"type": "STRING"},
        "series": {"type": "STRING"},
        "author": {"type": "STRING"},
        "language": {"type": "STRING", "enum": ["EN", "HE", "RU", "OTHER"]},
        "genres": {"type": "ARRAY", "items": {"type": "STRING"}},
    },
    "required": ["found", "title", "author", "language", "genres"],
}


class NotACover(Exception):
    """The picture could not be read as a book cover."""


def small_jpeg(file, max_side=MAX_SIDE) -> bytes:
    """The photo turned the right way up (phone photos say so in their EXIF), at most max_side px, as JPEG."""
    try:
        image = ImageOps.exif_transpose(Image.open(file))
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise NotACover from exc
    image = image.convert("RGB")
    image.thumbnail((max_side, max_side))
    out = io.BytesIO()
    image.save(out, "JPEG", quality=85)
    return out.getvalue()


def read_cover(file) -> dict:
    """-> {"title", "series", "author", "language", "genre_ids", "genre_names"}. Raises NotACover / AIUnavailable."""
    genres = {g.name.casefold(): g for g in Genre.objects.all()}
    prompt = PROMPT.format(genres=", ".join(g.name for g in genres.values()))
    reply = gemini.generate(
        [{"role": "user", "parts": [gemini.image_part(small_jpeg(file)), {"text": prompt}]}],
        temperature=0,
        max_output_tokens=2048,
        json_schema=SCHEMA,
    )
    data = gemini.json_of(reply)
    title = str(data.get("title") or "").strip()[:200]
    if not data.get("found") or not title:
        raise NotACover
    chosen = []
    for name in data.get("genres") or []:
        genre = genres.get(str(name).strip().casefold())
        if genre and genre not in chosen:
            chosen.append(genre)
    language = data.get("language")
    return {
        "title": title,
        "series": str(data.get("series") or "").strip()[:200],
        "author": str(data.get("author") or "").strip()[:200],
        "language": language if language in Listing.Language.values else "",
        "genre_ids": [g.id for g in chosen[:MAX_GENRES]],
        "genre_names": [g.name for g in chosen[:MAX_GENRES]],
    }
