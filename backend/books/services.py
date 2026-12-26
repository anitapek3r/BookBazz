"""Business logic for listings: closing (Sold/Bought), photos (cover, rotate) and profile statistics."""

import io
import posixpath
from collections import Counter
from decimal import Decimal
from functools import partial

from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models import Count
from django.utils import timezone
from django.utils.translation import gettext as _
from PIL import Image, ImageOps

from . import alerts
from .models import Listing, ListingPhoto


class ListingStateError(Exception):
    """Raised when a listing can't move to the requested state."""


def _refuse_hidden_and_drafts(listing: Listing) -> None:
    if listing.status == Listing.Status.HIDDEN:
        raise ListingStateError(_("A moderator removed this listing. You can only delete it."))
    if listing.status == Listing.Status.DRAFT:  # it has no photo and no price, so it can't be for sale
        raise ListingStateError(_("This book is a draft. Finish it and publish it first."))


@transaction.atomic
def make_cover(photo: ListingPhoto) -> list[ListingPhoto]:
    """Move a photo to the front (the first photo is the cover). The others keep their order."""
    photos = [photo, *photo.listing.photos.exclude(pk=photo.pk)]
    for position, p in enumerate(photos):
        p.position = position
    ListingPhoto.objects.bulk_update(photos, ["position"])
    return photos


def _reported(listing: Listing) -> bool:
    """A moderator still has to look at this book, so the files of its photos must stay."""
    from safety.models import Report

    return Report.objects.filter(listing=listing, status=Report.Status.OPEN).exists()


def replace_photo(photo: ListingPhoto, image) -> ListingPhoto:
    """Put another picture in the photo's place. Saved as a new file, so no browser keeps showing the old one."""
    old_name = photo.image.name
    photo.image.save(image.name, image)
    if not _reported(photo.listing):
        photo.image.storage.delete(old_name)
    return photo


def delete_photo(photo: ListingPhoto) -> None:
    if not _reported(photo.listing):
        photo.image.delete(save=False)
    photo.delete()


@transaction.atomic
def delete_listing(listing: Listing) -> None:
    """With its photos, unless a moderator still has to look at them."""
    files = [] if _reported(listing) else [photo.image for photo in listing.photos.all()]
    listing.delete()
    for file in files:
        transaction.on_commit(partial(file.storage.delete, file.name), robust=True)  # robust: a failure is only logged


def rotate_photo(photo: ListingPhoto) -> ListingPhoto:
    """Turn a photo a quarter to the right."""
    old_name = photo.image.name
    with photo.image.open("rb") as file, Image.open(file) as original:
        image_format = original.format if original.format in ("JPEG", "PNG", "WEBP") else "PNG"
        colours = original.info.get("icc_profile")  # without it, photos from newer phones look pale
        turned = ImageOps.exif_transpose(original).rotate(-90, expand=True)
    buffer = io.BytesIO()
    turned.save(buffer, image_format, quality=92, icc_profile=colours)
    root, _extension = posixpath.splitext(posixpath.basename(old_name))
    extension = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}[image_format]
    return replace_photo(photo, ContentFile(buffer.getvalue(), name=f"{root[:60]}.{extension}"))


@transaction.atomic
def close_listing(listing: Listing, final_price: Decimal, traded: bool = False) -> Listing:
    """Mark a listing as SOLD (Selling library) or BOUGHT (Buying library), for its final price or in a trade."""
    _refuse_hidden_and_drafts(listing)
    if listing.status != Listing.Status.ACTIVE:
        raise ListingStateError(
            _("This listing is already marked as sold.")
            if listing.status == listing.Status.SOLD
            else _("This listing is already marked as bought.")
        )
    listing.status = Listing.Status.SOLD if listing.library == Listing.Library.SELL else Listing.Status.BOUGHT
    listing.final_price = final_price
    listing.traded = traded
    listing.closed_at = timezone.now()
    listing.save(update_fields=["status", "final_price", "traded", "closed_at", "updated_at"])
    alerts.sync_listing(listing)  # sold / bought: its alerts go away
    return listing


@transaction.atomic
def reopen_listing(listing: Listing) -> Listing:
    """Undo Sold/Bought (e.g. pressed by mistake, or the deal fell through)."""
    _refuse_hidden_and_drafts(listing)
    if listing.status == Listing.Status.ACTIVE:
        raise ListingStateError(_("This listing is already active."))
    listing.status = Listing.Status.ACTIVE
    listing.final_price = None
    listing.traded = False
    listing.closed_at = None
    listing.save(update_fields=["status", "final_price", "traded", "closed_at", "updated_at"])
    alerts.sync_listing(listing)  # for sale / wanted again
    return listing


@transaction.atomic
def change_final_price(listing: Listing, final_price: Decimal, traded: bool = False) -> Listing:
    """Correct the price of a sold / bought book, or that it was traded. The date of the deal stays."""
    listing = Listing.objects.select_for_update().get(pk=listing.pk)  # it may be reopened at the same moment
    if listing.status not in (Listing.Status.SOLD, Listing.Status.BOUGHT):
        raise ListingStateError(_("Only a sold or bought book has a final price."))
    listing.final_price = final_price
    listing.traded = traded
    listing.save(update_fields=["final_price", "traded", "updated_at"])
    return listing


def _book_count(listings) -> int:
    """A single book counts 1; a bundle counts the number of books inside it."""
    rows = listings.annotate(items=Count("bundle_items")).values_list("is_bundle", "items")
    return sum(items if is_bundle else 1 for is_bundle, items in rows)


def _money(listings) -> Decimal:
    total = sum((price for price in listings.values_list("final_price", flat=True) if price is not None), Decimal("0"))
    return total.quantize(Decimal("0.01"))


def top_genre(user):
    """Most frequent genre across the user's Buying library (wishlist + bought). Ties -> alphabetical."""
    names = Listing.objects.filter(owner=user, library=Listing.Library.BUY).values_list("genres__name", flat=True)
    counts = Counter(name for name in names if name)
    if not counts:
        return None
    return min(counts.items(), key=lambda kv: (-kv[1], kv[0]))[0]


def user_stats(user) -> dict:
    mine = Listing.objects.filter(owner=user)
    sold = mine.filter(library=Listing.Library.SELL, status=Listing.Status.SOLD)
    bought = mine.filter(library=Listing.Library.BUY, status=Listing.Status.BOUGHT)
    return {
        "money_earned": _money(sold),
        "money_spent": _money(bought),
        "books_sold": _book_count(sold),
        "books_bought": _book_count(bought),
        "top_genre": top_genre(user),
        "active_selling": mine.filter(library=Listing.Library.SELL, status=Listing.Status.ACTIVE).count(),
        "active_wishlist": mine.filter(library=Listing.Library.BUY, status=Listing.Status.ACTIVE).count(),
        "drafts": mine.filter(status=Listing.Status.DRAFT).count(),
        "removed": mine.filter(status=Listing.Status.HIDDEN).count(),  # by a moderator
    }


def genres_bought(user) -> list[dict]:
    """
    For the "Genres you've bought" chart: how many books of each genre the user has bought,
    most first (ties alphabetical). A bundle counts as the number of books inside it, like the stats.
    """
    bought = (
        Listing.objects.filter(owner=user, library=Listing.Library.BUY, status=Listing.Status.BOUGHT)
        .annotate(items=Count("bundle_items"))
        .prefetch_related("genres")
    )
    counts = Counter()
    for listing in bought:
        books = listing.items if listing.is_bundle else 1
        for genre in listing.genres.all():
            counts[genre.name] += books
    return [{"genre": name, "books": n} for name, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))]


def user_insights(user) -> dict:
    """Everything on the Explore My Stats page except the history lists (those use /api/listings/?status=)."""
    return {**user_stats(user), "genres_bought": genres_bought(user)}


def refresh_cover(listing: Listing) -> None:
    """Wishlist books get their cover from Open Library (books/covers.py); books for sale use their own photos."""
    from .covers import find_cover_url

    if listing.library != Listing.Library.BUY:
        return
    url = find_cover_url(listing.isbn, listing.title, listing.author)
    if url != listing.cover_url:
        listing.cover_url = url
        listing.save(update_fields=["cover_url", "updated_at"])
