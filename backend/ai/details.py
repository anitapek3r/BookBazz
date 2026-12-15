"""
"Details" text for a new listing, written from the book's own description after an ISBN scan.

Gemini (if a key is set) turns the publisher's blurb into 2-3 short, spoiler-free sentences in the book's
language. Without AI (or if it fails) we use the start of the description itself. The user can edit either.
"""

import html
import re

from django.core.cache import cache

from books import isbn as isbn_lookup

from . import gemini

MAX_FALLBACK_CHARS = 400
CACHE_SECONDS = 60 * 60 * 24

PROMPT = """Write the "Details" text for a second-hand book listing, from the book description below.
2-3 short sentences, at most 60 words, saying what the book is about. Write in the same language as the
description. No spoilers, no price, no book condition, no marketing hype, no quotes from reviews, plain text only.

Title: {title}
Author: {author}
Description:
{description}"""


def clean(text: str) -> str:
    """Descriptions from Google Books can contain HTML; Open Library ones sometimes have markdown links."""
    text = re.sub(r"<[^>]+>", " ", text or "")
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"-{3,}.*", "", text, flags=re.S)  # Open Library "----------" source footers
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def shorten(text: str, limit: int = MAX_FALLBACK_CHARS) -> str:
    """First whole sentences that fit in `limit` characters."""
    if len(text) <= limit:
        return text
    sentences = re.split(r"(?<=[.!?])\s+", text)
    out = ""
    for sentence in sentences:
        if len(out) + len(sentence) + 1 > limit:
            break
        out = f"{out} {sentence}".strip()
    return out or text[: limit - 1].rsplit(" ", 1)[0] + "…"


def listing_details(raw_isbn: str) -> dict:
    """{"details": str, "source": "gemini" | "description" | "none"}. Raises isbn errors for bad/unknown ISBNs."""
    isbn = isbn_lookup.normalize_isbn(raw_isbn)
    cache_key = f"isbn-details:{isbn}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached
    book = isbn_lookup.lookup_isbn(isbn)
    description = clean(isbn_lookup.book_description(isbn))
    if not description:
        return {"details": "", "source": "none"}
    result = {"details": shorten(description), "source": "description"}
    if gemini.enabled():
        try:
            prompt = PROMPT.format(title=book["title"], author=book["author"], description=description[:4000])
            text = gemini.text_of(gemini.generate([{"role": "user", "parts": [{"text": prompt}]}], temperature=0.4))
            if text:
                result = {"details": text[:800], "source": "gemini"}
        except gemini.AIUnavailable:
            pass  # keep the shortened description
    cache.set(cache_key, result, CACHE_SECONDS)
    return result
