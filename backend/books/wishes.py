"""
Does a book for sale answer a wish? One answer for the wishlist alerts (books/alerts.py) and TRADE (chat/trades.py).

A wishlist book is wanted in one or more languages; each language can have its own title and author
(Listing.translations), e.g. "Pride and Prejudice" / Jane Austen in English, "גאווה ודעה קדומה" / ג'יין אוסטן in Hebrew.
A book for sale answers the wish when all of these are right:
  language   one of the wanted languages
  title      one of the wish's titles (books/text.py: capitals, accents, spaces and symbols ignored)
  author     the author written next to that title (see same_author)
and the same kind of listing:
  wished book   <-> a book with that title, or a bundle with that book inside it
  wished bundle <-> a bundle with that series name
"""

from .models import Listing
from .text import same_author, search_key


def names_of(wish: Listing) -> list[tuple[str, str]]:
    """Every (title, author) the wish goes by. Prefetch "translations". A language left empty uses the main ones."""
    names = [(wish.title, wish.author)]
    names += [(t.title or wish.title, t.author or wish.author) for t in wish.translations.all()]
    return names


def languages_of(wish: Listing) -> set[str]:
    return {wish.language, *(t.language for t in wish.translations.all())}


def title_keys(wish: Listing) -> set[str]:
    return {search_key(title) for title, _ in names_of(wish)} - {""}


def answers(wish: Listing, offer: Listing) -> tuple[bool, str] | None:
    """(in_bundle, the wished book's title inside the bundle) if `offer` is what `wish` asks for, else None.
    Says nothing about who owns them. Prefetch the offer's "bundle_items"."""
    if offer.language not in languages_of(wish):
        return None
    names = [(search_key(title), author) for title, author in names_of(wish)]

    def wanted(title, author):
        key = search_key(title)
        return bool(key) and any(key == name and same_author(author, by) for name, by in names)

    if wish.is_bundle == offer.is_bundle and wanted(offer.title, offer.author):
        return False, ""
    if offer.is_bundle and not wish.is_bundle:
        for item in offer.bundle_items.all():
            if wanted(item.title, item.author or offer.author):
                return True, item.title
    return None
