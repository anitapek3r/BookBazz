"""
Finding a book from plain words in Bazz's chat: "a fantasy series in Hebrew under 50 shekels" becomes the Market's own
filters. The AI fills them in (site_help.ask, one request for questions and books alike).

Every value from the AI is checked in clean() (unknown genres dropped, prices >= 0, min <= max), so the result is always
a valid Market query. find() runs it with the same filter code as the Market page.
"""

from decimal import Decimal, InvalidOperation
from urllib.parse import urlencode

from django.http import QueryDict

from books.filters import MarketFilter
from books.models import Genre, Listing

from .agent import MAX_SUGGESTIONS, genre_name, market_candidates

ORDERINGS = ("newest", "price", "-price")

# How the AI should fill in the filters (part of Bazz's system prompt; {genres} is filled in by site_help)
FILTER_GUIDE = """- search: words that must be in the title, series or author (e.g. "Harry Potter", "Tolkien"). Not genre words,
  languages or prices. "" if none.
- languages: the languages of the book wanted: EN (English), HE (Hebrew), RU (Russian), OTHER.
- genres: genres from this list only: {genres}.
- conditions: from NEW, LIKE_NEW, VERY_GOOD, GOOD, ACCEPTABLE. "good or better" = NEW, LIKE_NEW, VERY_GOOD, GOOD.
- bundle: "only" for sets / series / bundles of several books, "single" for single books only, else "any".
- min_price, max_price: in shekels, or null.
- ordering: "price" (cheapest first), "-price" (most expensive first), else "newest"."""

FILTER_FIELDS = {
    "search": {"type": "STRING"},
    "languages": {"type": "ARRAY", "items": {"type": "STRING", "enum": list(Listing.Language.values)}},
    "genres": {"type": "ARRAY", "items": {"type": "STRING"}},
    "conditions": {"type": "ARRAY", "items": {"type": "STRING", "enum": list(Listing.Condition.values)}},
    "bundle": {"type": "STRING", "enum": ["any", "only", "single"]},
    "min_price": {"type": "NUMBER", "nullable": True},
    "max_price": {"type": "NUMBER", "nullable": True},
    "ordering": {"type": "STRING", "enum": list(ORDERINGS)},
}


def _price(value) -> str | None:
    try:
        price = Decimal(str(value)).quantize(Decimal("1"))
    except (InvalidOperation, ValueError, TypeError):
        return None
    return str(price) if price >= 0 else None


def clean(data: dict) -> dict:
    """The AI's answer as Market filters: {search, language[], genre[] (ids), condition[], is_bundle, min_price,
    max_price, ordering}; anything unknown is dropped."""
    genres = {g.name.casefold(): g.id for g in Genre.objects.all()}
    pick = lambda values, allowed: list(dict.fromkeys(v for v in values or [] if v in allowed))  # noqa: E731
    low, high = _price(data.get("min_price")), _price(data.get("max_price"))
    if low is not None and high is not None and Decimal(low) > Decimal(high):
        low, high = high, low
    return {
        "search": str(data.get("search") or "").strip()[:100],
        "language": pick(data.get("languages"), Listing.Language.values),
        "genre": list(
            dict.fromkeys(genres[n] for n in (str(x).casefold() for x in data.get("genres") or []) if n in genres)
        ),
        "condition": pick(data.get("conditions"), Listing.Condition.values),
        "is_bundle": {"only": "true", "single": "false"}.get(data.get("bundle"), ""),
        "min_price": low or "",
        "max_price": high or "",
        "ordering": data.get("ordering") if data.get("ordering") in ORDERINGS else "newest",
    }


def find(user, filters: dict) -> dict:
    """-> {"suggestions": [{"listing", "reason"}] (up to 3, never the reader's own), "market_query": the address part
    that opens the same search in the Market, "" when there is nothing more to see there}."""
    pairs = [(k, v) for k, value in filters.items() for v in (value if isinstance(value, list) else [value]) if v != ""]
    query = urlencode([(k, v) for k, v in pairs if (k, v) != ("ordering", "newest")])
    order = {"newest": "-created_at"}.get(filters["ordering"], filters["ordering"])
    found = MarketFilter(QueryDict(query), queryset=market_candidates(user, "ANY")).qs.order_by(order, "-id")
    listings = list(found[: MAX_SUGGESTIONS + 1])
    return {
        "suggestions": [
            {"listing": b, "reason": ", ".join(genre_name(g.name) for g in b.genres.all())}
            for b in listings[:MAX_SUGGESTIONS]
        ],
        "market_query": query if len(listings) > MAX_SUGGESTIONS else "",
    }
