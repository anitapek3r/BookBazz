"""
Drafts (docs/spiral/turn-2.md and turn-3.md): books read from a photo of a shelf, saved before they have a photo,
condition, price or genre. The owner fills these in and publishes them. Only the owner sees a draft: everything that shows
books to others asks for ACTIVE ones. R15... = the rules of the specifications.
"""

from collections.abc import Mapping

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _
from rest_framework import serializers

from . import alerts
from .models import MAX_DETAILS, Genre, Listing
from .serializers import ListingSerializer
from .services import ListingStateError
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


class DraftEditSerializer(serializers.ModelSerializer):
    """R28: a draft needs a title, the rest can still be empty. What is filled in must be valid."""

    genres = serializers.PrimaryKeyRelatedField(queryset=Genre.objects.all(), many=True, required=False)
    language = serializers.ChoiceField(choices=Listing.Language.choices, allow_blank=True, required=False)

    class Meta:
        model = Listing
        fields = ("title", "author", "condition", "language", "genres", "price", "details", "isbn")
        extra_kwargs = {
            "author": {"allow_blank": True, "required": False},
            "isbn": {"max_length": 20},
            "details": {"max_length": MAX_DETAILS},
        }

    validate_isbn = ListingSerializer.validate_isbn

    def to_representation(self, instance):
        return ListingSerializer(instance, context=self.context).data


def _missing(draft: Listing, changes: dict) -> dict:
    """R29: what a book for sale needs and this draft won't have after the changes: {field: [message]}."""
    needed = {
        "author": _("Enter the author."),
        "condition": _("Choose the condition of your copy."),
        "language": _("Choose the language."),
        "price": _("Enter a price."),
    }
    missing = {name: [text] for name, text in needed.items() if changes.get(name, getattr(draft, name)) in ("", None)}
    if not (changes["genres"] if "genres" in changes else draft.genres.exists()):
        missing["genres"] = [_("Choose at least one genre.")]
    if not draft.photos.exists():
        missing["photos"] = [_("Add at least one photo of your copy.")]
    return missing


@transaction.atomic
def publish(user, pk: int, data, context: dict) -> Listing:
    """Save the form and put the draft up for sale, all or nothing (R29). It counts as new from now on (R33)."""
    listing = Listing.objects.select_for_update().get(pk=pk, owner=user)  # a second press waits here (R31)
    if listing.status != Listing.Status.DRAFT:
        raise ListingStateError(_("This book isn't a draft any more."))
    form = DraftEditSerializer(listing, data=data, partial=True, context=context)
    if not form.is_valid() and not isinstance(data, Mapping):  # not a form at all
        raise serializers.ValidationError(form.errors)
    changes = form.validated_data if form.is_valid() else {name: data.get(name) for name in data}
    errors = {**_missing(listing, changes), **form.errors}
    if errors:
        raise serializers.ValidationError(errors)
    listing = form.save(status=Listing.Status.ACTIVE, created_at=timezone.now())
    alerts.sync_listing(listing)  # R32: readers who wish for it hear about it now
    return listing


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
