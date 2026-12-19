"""
Search keys: how BookBazz compares titles and authors.

Capital letters, accents, Hebrew vowel points and symbols don't matter, so "JRR tolkien" finds "J.R.R. Tolkien",
"Gabriel Garcia Marquez" finds "Gabriel García Márquez", and "Harry Potter and the Sorcerers Stone" matches a
wishlist "Harry Potter and the Sorcerer's Stone" in a TRADE. The text itself is always shown as the user typed it.
"""

import re
import unicodedata


def search_key(text: str) -> str:
    """'J.R.R. Tolkien' -> 'jrrtolkien', 'García Márquez' -> 'garciamarquez': lower case, no accents, letters and
    digits only (spaces too are dropped, so 'J. R. R.' = 'JRR')."""
    decomposed = unicodedata.normalize("NFKD", text or "")
    no_marks = "".join(ch for ch in decomposed if not unicodedata.combining(ch))  # é -> e, ё -> е, Hebrew niqqud
    return "".join(ch for ch in no_marks.casefold() if ch.isalnum())


def same_author(one: str, other: str) -> bool:
    """Is it the same author, however it was typed? "J.R.R. Tolkien" = "JRR Tolkien" = "Tolkien, J. R. R." = "Tolkien",
    "J.K. Rowling" = "Joanne Rowling"; "Frank Herbert" is not "Brian Herbert". Single initials are skipped, then all
    the words of the shorter name must be in the longer one."""
    if search_key(one) == search_key(other):
        return True

    def words(name):
        keys = (search_key(word) for word in re.split(r"[\s.,;&/-]+", name or ""))
        return {key for key in keys if len(key) > 1}

    a, b = words(one), words(other)
    return bool(a and b) and (a <= b or b <= a)


def search_terms(query: str) -> list[str]:
    """What the user typed in a search box -> one key per word ('JRR  tolkien!' -> ['jrr', 'tolkien'])."""
    return [key for key in (search_key(word) for word in (query or "").split()) if key]


def search_text(*texts: str) -> str:
    """The stored search field: the keys of all the texts, between '|' so a search word can't join two of them."""
    return "|" + "|".join(search_key(text) for text in texts if text) + "|"


def filter_search(queryset, query: str):
    """Listings whose title, author or bundle books contain every word of `query` (by search key)."""
    for term in search_terms(query):
        queryset = queryset.filter(search_text__contains=term)
    return queryset
