"""
The AI book agent ("Find me a book" on the Explore My Stats page).

It only ever recommends listings that are for sale in the BookBazz Market right now:

1. The user picks a mode — "like" (something I'll like, in one or more genres they choose), "new" (try a genre I
   haven't read) or "random" (surprise me, optionally in one genre) — and a language ("Show me more" repeats it with
   the ids already shown in `exclude`). Chosen genres are enforced by the server, like the language.
   "random" needs no AI: random_suggest() draws 3 books at random from the same Market candidates.
2. We build a taste profile from their Buying library: wishlist titles/authors, genres they buy, what they bought.
3. Gemini gets the profile and two tools:
     search_market(text?, genre?)  -> runs a real Market search (language and the user's own books enforced here)
     recommend(message, picks[])   -> its final answer: listing ids + a reason for each
   It may search up to MAX_SEARCHES times, then must call recommend.
4. Every pick is checked on the server: it must have come back from search_market in this conversation, still be
   ACTIVE in someone else's Selling library, match the language, and (mode "new") include a genre the user hasn't
   tried. Anything else is dropped — the AI can't invent a book.
5. No key / quota used up / no usable picks → builtin_suggest() does the same job with simple scoring rules.

Result: {"source": "gemini"|"builtin", "message": str, "suggestions": [{"listing": Listing, "reason": str}]}
"""

import json
import logging
import random
from collections import Counter

from django.utils import translation
from django.utils.translation import gettext as _
from django.utils.translation import ngettext

from books.models import Genre, Listing
from books.text import filter_search, search_key

from . import gemini

log = logging.getLogger(__name__)

MODES = ("like", "new", "random")
LANGUAGES = ("EN", "HE", "RU", "OTHER", "ANY")
MAX_SUGGESTIONS = 3
MAX_SEARCHES = 4
SEARCH_LIMIT = 12
# Book languages as told to Gemini (always English) ...
LANGUAGE_NAMES = {"EN": "English", "HE": "Hebrew", "RU": "Russian", "OTHER": "another language", "ANY": "any language"}


def language_name(code: str) -> str:
    """... and as shown to the reader, in the site language ("in {language}": "in English" / "באנגלית")."""
    return {
        "EN": _("English"),
        "HE": _("Hebrew"),
        "RU": _("Russian"),
        "OTHER": _("another language"),
        "ANY": _("any language"),
    }[code]


def genre_name(name: str) -> str:
    """Genre names are stored in English; the reader sees them in the site language."""
    return _(name)


def normalize(title: str) -> str:
    """Compare titles/authors the way the Market search does (capitals, accents, symbols ignored)."""
    return search_key(title)


# --------------------------------------------------------------------------- taste profile


def taste_profile(user) -> dict:
    """What we know about the user's taste — only book data, never their email or name."""
    buying = Listing.objects.filter(owner=user, library=Listing.Library.BUY).prefetch_related("genres")
    wishlist = [b for b in buying if b.status == Listing.Status.ACTIVE]
    bought = [b for b in buying if b.status == Listing.Status.BOUGHT]
    genre_counts = Counter(g.name for b in buying for g in b.genres.all())
    return {
        "wishlist": [{"title": b.title, "author": b.author} for b in wishlist[:30]],
        "bought": [{"title": b.title, "author": b.author} for b in bought[:30]],
        "favorite_genres": [{"genre": g, "books": n} for g, n in genre_counts.most_common(8)],
        "known_genres": sorted(genre_counts),
        "_wished_titles": {normalize(b.title) for b in wishlist},
        "_wished_authors": {normalize(b.author) for b in wishlist if b.author},
        "_bought_titles": {normalize(b.title) for b in bought},
        "_genre_counts": genre_counts,
    }


def public_profile(profile: dict) -> dict:
    return {k: v for k, v in profile.items() if not k.startswith("_")}


# --------------------------------------------------------------------------- the market tool


def join_names(names) -> str:
    names = list(names)
    if len(names) == 1:
        return names[0]
    return _("{first} and {last}").format(first=", ".join(names[:-1]), last=names[-1])


def market_candidates(user, language: str, exclude=(), genres=()):
    """ACTIVE listings in other people's Selling libraries, in the chosen language (minus ones already shown).
    `genres`: genre names the reader chose — a listing needs at least one of them."""
    qs = (
        Listing.objects.visible_to(user)
        .filter(library=Listing.Library.SELL)
        .exclude(owner=user)
        .select_related("owner")
        .prefetch_related("genres", "photos", "bundle_items", "owner__pickup_cities")
    )
    if language != "ANY":
        qs = qs.filter(language=language)
    if exclude:
        qs = qs.exclude(pk__in=exclude)
    if genres:
        qs = qs.filter(genres__name__in=list(genres)).distinct()
    return qs


def search_market(
    user, language: str, text: str = "", genre: str = "", profile: dict | None = None, exclude=(), genres=()
) -> list[dict]:
    """The agent's tool. Language and chosen genres come from the user's choice, not from the model."""
    qs = market_candidates(user, language, exclude, genres)
    qs = filter_search(qs, text)
    if genre:
        qs = qs.filter(genres__name__iexact=genre).distinct()
    bought = (profile or {}).get("_bought_titles", set())
    results = []
    for listing in qs.order_by("-created_at", "-id")[: SEARCH_LIMIT * 2]:
        if normalize(listing.title) in bought:
            continue
        results.append(describe(listing))
        if len(results) == SEARCH_LIMIT:
            break
    return results


def genres_of(listing: Listing) -> list[str]:
    return [g.name for g in listing.genres.all()]


def describe(listing: Listing) -> dict:
    return {
        "listing_id": listing.id,
        "title": listing.title,
        "author": listing.author,
        "genres": [g.name for g in listing.genres.all()],
        "language": listing.language,
        "condition": listing.condition,
        "price_ils": str(listing.price),
        "is_bundle": listing.is_bundle,
        "books_in_bundle": [b.title for b in listing.bundle_items.all()] if listing.is_bundle else [],
    }


# --------------------------------------------------------------------------- checking picks


def valid_listing(
    user, listing_id, language: str, mode: str, profile: dict, seen: set, exclude=(), genres=()
) -> Listing | None:
    try:
        listing_id = int(listing_id)
    except (TypeError, ValueError):
        return None
    if listing_id not in seen:
        return None  # the model never got this id from search_market: refuse it
    listing = market_candidates(user, language, exclude, genres).filter(pk=listing_id).first()
    if listing is None:
        return None
    if (
        mode == "new"
        and profile["known_genres"]
        and not {g.name for g in listing.genres.all()} - set(profile["known_genres"])
    ):
        return None  # "try a new genre" must actually bring a genre they haven't tried
    return listing


# --------------------------------------------------------------------------- Gemini agent

SYSTEM_PROMPT = """You are Bazz, the friendly orange mascot of BookBazz, a second-hand book market.
You help one reader find a book to buy that is for sale in the BookBazz Market right now.

Rules:
- You may ONLY recommend listings returned by the search_market tool in this conversation, by their listing_id.
  Never invent a book, title or id. If nothing fits, recommend nothing and say so kindly.
- The reader already chose the language; search_market only returns books in that language.
- If the reader chose genres (chosen_genres), search_market only returns books in those genres: find the ones
  closest to their taste among them.
- Mode "like": find books close to their taste — wishlist titles first, then their favorite genres and authors.
- Mode "new": suggest a genre they have NOT read (not in known_genres) that still suits them; say which genre and why.
- Never suggest a book they already bought.
- Search a few different ways (by title from the wishlist, by genre), then call recommend with up to 3 picks.
- Write `message` and every reason in the reader's language (reply_language). In Hebrew, address the reader in the
  singular form of reader_gender (male / female); if it is "unknown", phrase it so no gender is needed.
- Reasons: 1-2 short, warm sentences that mention why it fits this reader. No prices, no spoilers.
"""

TOOLS = [
    {
        "functionDeclarations": [
            {
                "name": "search_market",
                "description": "Search the BookBazz Market (books for sale right now). Returns up to 12 listings.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "text": {"type": "string", "description": "Words from a title, series or author. Optional."},
                        "genre": {"type": "string", "description": "Exact genre name from available_genres. Optional."},
                    },
                },
            },
            {
                "name": "recommend",
                "description": "Final answer: up to 3 listings from search results, each with a reason.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "message": {"type": "string", "description": "One friendly sentence introducing the picks."},
                        "picks": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "listing_id": {"type": "integer"},
                                    "reason": {"type": "string"},
                                },
                                "required": ["listing_id", "reason"],
                            },
                        },
                    },
                    "required": ["message", "picks"],
                },
            },
        ]
    }
]


def gemini_suggest(user, mode: str, language: str, profile: dict, exclude=(), genres=()) -> dict:
    """Run the agent loop. Raises gemini.AIUnavailable if Gemini can't be used or gives nothing usable."""
    request = {
        "mode": mode,
        "language": LANGUAGE_NAMES[language],
        "reply_language": "Hebrew" if (translation.get_language() or "").startswith("he") else "English",
        "reader": public_profile(profile),
        "available_genres": list(genres) or list(Genre.objects.order_by("name").values_list("name", flat=True)),
    }
    if request["reply_language"] == "Hebrew":
        # grammar only (Hebrew "you" differs for a man and a woman); never the name or email
        request["reader_gender"] = {"M": "male", "F": "female"}.get(user.gender, "unknown")
    if genres:
        request["chosen_genres"] = list(genres)
    contents = [{"role": "user", "parts": [{"text": "Find me a book.\n" + json.dumps(request, ensure_ascii=False)}]}]
    seen: set[int] = set()
    searches = 0
    while True:
        must_finish = searches >= MAX_SEARCHES
        tool_config = {"functionCallingConfig": {"mode": "ANY"}}
        if must_finish:
            tool_config["functionCallingConfig"]["allowedFunctionNames"] = ["recommend"]
        reply = gemini.generate(contents, system=SYSTEM_PROMPT, tools=TOOLS, tool_config=tool_config)
        contents.append(reply)
        calls = gemini.function_calls(reply)
        if not calls:
            raise gemini.AIUnavailable("Gemini answered without using the tools")

        final = next((args for name, args in calls if name == "recommend"), None)
        if final is not None:
            return _checked_answer(user, mode, language, profile, seen, final, exclude, genres)

        answers = []
        for name, args in calls:
            if name != "search_market" or searches >= MAX_SEARCHES:
                answers.append(gemini.function_response(name, {"error": "Not available now. Call recommend."}))
                continue
            searches += 1
            results = search_market(
                user, language, args.get("text", ""), args.get("genre", ""), profile, exclude, genres
            )
            seen.update(r["listing_id"] for r in results)
            answers.append(gemini.function_response(name, {"results": results}))
        contents.append({"role": "user", "parts": answers})


def _checked_answer(user, mode, language, profile, seen, final: dict, exclude=(), genres=()) -> dict:
    suggestions, used = [], set()
    for pick in final.get("picks") or []:
        if not isinstance(pick, dict):
            continue
        listing = valid_listing(user, pick.get("listing_id"), language, mode, profile, seen, exclude, genres)
        if listing is None or listing.id in used:
            continue
        used.add(listing.id)
        reason = str(pick.get("reason", "")).strip()[:300] or _("Bazz thinks you'll like this one.")
        suggestions.append({"listing": listing, "reason": reason})
        if len(suggestions) == MAX_SUGGESTIONS:
            break
    if not suggestions:
        raise gemini.AIUnavailable("Gemini made no valid picks")
    message = str(final.get("message", "")).strip()[:300] or _("Here's what I found in the Market for you:")
    return {"source": "gemini", "message": message, "suggestions": suggestions}


# --------------------------------------------------------------------------- built-in fallback


def builtin_suggest(user, mode: str, language: str, profile: dict, exclude=(), genres=()) -> dict:
    """No AI: score every candidate with simple rules and explain the score."""
    known = set(profile["known_genres"])
    counts = profile["_genre_counts"]
    scored = []
    for listing in market_candidates(user, language, exclude, genres).order_by("-created_at", "-id")[:300]:
        title = normalize(listing.title)
        if title in profile["_bought_titles"]:
            continue
        listing_genres = genres_of(listing)
        inner = {normalize(b.title) for b in listing.bundle_items.all()}
        if mode == "new":
            fresh = [g for g in listing_genres if g not in known]
            if known and not fresh:
                continue
            score = len(fresh) + 0.1
            reason = (
                _("Something different: {genre} — a genre you haven't tried yet.").format(genre=genre_name(fresh[0]))
                if fresh and known
                else _("A fresh pick from the Market to start exploring.")
            )
        else:
            score, reason = 0.0, ""
            wished = profile["_wished_titles"] & ({title} | inner)
            if wished:
                score += 10
                reason = (
                    _("It's on your wishlist — inside this bundle!")
                    if title not in wished
                    else _("It's on your wishlist!")
                )
            if normalize(listing.author) in profile["_wished_authors"]:
                score += 4
                reason = reason or _("You wished for other books by {author}.").format(author=listing.author)
            liked = [g for g in listing_genres if counts.get(g)]
            if liked:
                score += sum(counts[g] for g in liked)
                reason = reason or _("You like {genre} books.").format(genre=genre_name(liked[0]))
            if score == 0:
                if not genres:
                    continue
                # the reader asked for these genres: any book in them is a fair pick, ranked after the closer ones
                score = 0.5
                chosen = next(g for g in listing_genres if g in genres)
                reason = _("A {genre} book, like you asked.").format(genre=genre_name(chosen))
        scored.append((score, listing, reason))
    scored.sort(key=lambda item: -item[0])
    suggestions = [{"listing": b, "reason": r} for _, b, r in scored[:MAX_SUGGESTIONS]]
    chosen = join_names(genre_name(g) for g in genres) if genres else ""
    if suggestions:
        if mode == "new":
            message = _("Here are some genres you haven't read yet:")
        elif genres:
            message = _("Here are some {genres} books for you:").format(genres=chosen)
        else:
            message = _("Based on your wishlist and favorite genres:")
    elif exclude:
        message = _("That's everything I found for you for now. Try other genres or another language!")
    elif genres:
        message = _("I couldn't find a matching {genres} book in {language} in the Market right now.").format(
            genres=chosen, language=language_name(language)
        )
    else:
        message = _("I couldn't find a matching book in {language} in the Market right now.").format(
            language=language_name(language)
        )
    return {"source": "builtin", "message": message, "suggestions": suggestions}


# --------------------------------------------------------------------------- entry point


def random_suggest(user, language: str, genre: Genre | None, profile: dict, exclude=()) -> dict:
    """Up to 3 random Market books (optionally in one genre) — same rules: for sale now, not mine, not bought."""
    qs = market_candidates(user, language, exclude)
    if genre is not None:
        qs = qs.filter(genres=genre).distinct()
    ids = [pk for pk, title in qs.values_list("id", "title") if normalize(title) not in profile["_bought_titles"]]
    picked = random.sample(ids, min(MAX_SUGGESTIONS, len(ids)))
    by_id = qs.in_bulk(picked)
    lang = language_name(language)
    suggestions = []
    for pk in picked:
        listing = by_id[pk]
        if genre:
            reason = _("A random {genre} pick.").format(genre=genre_name(genre.name))
        else:
            names = ", ".join(genre_name(g.name) for g in listing.genres.all()) or _("a surprise")
            reason = _("A random pick: {genres}.").format(genres=names)
        suggestions.append({"listing": listing, "reason": reason})
    count = len(suggestions)
    if suggestions and genre:
        message = ngettext(
            "Here is {count} random {genre} book in {language}:",
            "Here are {count} random {genre} books in {language}:",
            count,
        ).format(count=count, genre=genre_name(genre.name), language=lang)
    elif suggestions:
        message = ngettext(
            "Here is {count} random book in {language}:", "Here are {count} random books in {language}:", count
        ).format(count=count, language=lang)
    elif exclude and genre:
        message = _("That's every {genre} book in {language} in the Market right now. Try another genre!").format(
            genre=genre_name(genre.name), language=lang
        )
    elif exclude:
        message = _("That's every book in {language} in the Market right now. Try another genre!").format(language=lang)
    elif genre:
        message = _("There are no {genre} books in {language} for sale right now. Try another genre!").format(
            genre=genre_name(genre.name), language=lang
        )
    else:
        message = _("There are no books in {language} for sale right now. Try another genre!").format(language=lang)
    return {"source": "random", "message": message, "suggestions": suggestions}


def suggest(user, mode: str, language: str, exclude=(), genre: Genre | None = None, genres=()) -> dict:
    """`exclude`: listing ids already shown in this chat ("Show me more"). `genre`: one genre for mode "random".
    `genres`: the genres chosen for mode "like" (Genre objects or names; empty = any genre)."""
    profile = taste_profile(user)
    exclude = set(exclude)
    if mode == "random":
        return random_suggest(user, language, genre, profile, exclude)
    names = tuple(sorted({getattr(g, "name", g) for g in genres})) if mode == "like" else ()
    if gemini.enabled():
        try:
            return gemini_suggest(user, mode, language, profile, exclude, names)
        except gemini.AIUnavailable as exc:
            log.info("Book agent falling back to built-in suggestions: %s", exc)
    return builtin_suggest(user, mode, language, profile, exclude, names)
