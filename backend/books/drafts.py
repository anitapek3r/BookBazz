"""
Drafts (docs/spiral/turn-2.md): books read from a photo of a shelf, saved before they have a photo, condition, price or
genre. Only the owner sees them: everything that shows books to others asks for ACTIVE ones. R15... = the spec's rules.
"""

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils.translation import gettext as _
from rest_framework import serializers

from .models import Listing
from .text import same_author, search_key

MAX_AT_ONCE = 40  # R19: as many as one photo gives
MAX_DRAFTS = 200  # R22: per account


class TooManyDrafts(Exception):
    """The account would have more than MAX_DRAFTS drafts."""


class DraftSerializer(serializers.ModelSerializer):
    """R15: a title, and the author and language if they are known. The lengths are the model's."""

    language = serializers.ChoiceField(choices=Listing.Language.choices, allow_blank=True, default="")

    class Meta:
        model = Listing
        fields = ("title", "author", "language")
        extra_kwargs = {"author": {"allow_blank": True, "default": ""}}


class DraftsSerializer(serializers.Serializer):
    books = serializers.ListField(child=DraftSerializer(), min_length=1, max_length=MAX_AT_ONCE)


@transaction.atomic
def create_drafts(user, books: list[dict]) -> list[Listing]:
    """Save all the books or none. The same book twice is allowed: two volumes, two copies (R20)."""
    get_user_model().objects.select_for_update().get(pk=user.pk)  # two saves at once can't pass the limit together
    mine = Listing.objects.filter(owner=user, status=Listing.Status.DRAFT)
    if mine.count() + len(books) > MAX_DRAFTS:
        raise TooManyDrafts(
            _("You can have at most {max} drafts. Delete some you don't need first.").format(max=MAX_DRAFTS)
        )
    # The library shows the newest first, so the last book is saved first: the drafts stay in the shelf's order.
    return [
        Listing.objects.create(owner=user, library=Listing.Library.SELL, status=Listing.Status.DRAFT, **book)
        for book in reversed(books)
    ]


def mark_owned(user, books: list[dict]) -> list[dict]:
    """R21: adds "owned" to each book: does the user already have it for sale or as a draft?"""
    mine: dict[str, list[str]] = {}
    rows = Listing.objects.filter(
        owner=user,
        library=Listing.Library.SELL,
        status__in=[Listing.Status.ACTIVE, Listing.Status.DRAFT],
        title_key__in=[search_key(book["title"]) for book in books],
    )
    for key, author in rows.values_list("title_key", "author"):
        mine.setdefault(key, []).append(author)

    def owned(book):
        authors = mine.get(search_key(book["title"]), [])
        return any(not a or not book["author"] or same_author(a, book["author"]) for a in authors)  # unknown = maybe

    return [{**book, "owned": owned(book)} for book in books]
