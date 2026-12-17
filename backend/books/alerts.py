"""
Wishlist alerts: tell users when a book from their wishlist is for sale in the Market.

A book for sale matches a wish the same way TRADE matches (by title search key, books/text.py: capitals, accents,
spaces and symbols ignored):
  wished book   <-> a book for sale with that title, or a bundle for sale with a book of that title inside it
  wished bundle <-> a bundle for sale with that series name
Never your own books. Only ACTIVE listings on both sides: when either is sold / bought / deleted the alert goes away,
when it is reopened or edited the alerts are worked out again (sync_listing). New alerts are pushed to the wisher's
browser over the WebSocket, like chat messages. An alert the user deletes is only marked `dismissed_at`, so syncing
the same pair again doesn't bring it back; if the match ends (e.g. the book is sold) the row goes, and a later new
match is a new alert.
"""

from django.db import transaction
from django.db.models import Q

from .models import Listing, WishlistAlert
from .text import search_key


def match(wish: Listing, offer: Listing) -> tuple[bool, str] | None:
    """(in_bundle, matched title inside the bundle) if `offer` (for sale) is what `wish` asks for, else None."""
    wanted = search_key(wish.title)
    if not wanted or wish.owner_id == offer.owner_id:
        return None
    if wish.is_bundle:
        return (False, "") if offer.is_bundle and offer.title_key == wanted else None
    if not offer.is_bundle:
        return (False, "") if offer.title_key == wanted else None
    for item in offer.bundle_items.all():
        if search_key(item.title) == wanted:
            return True, item.title
    return None


def _active(library):
    return Listing.objects.filter(library=library, status=Listing.Status.ACTIVE)


def wishes_for(offer: Listing):
    """Other users' ACTIVE wishes that this book / bundle for sale answers: [(wish, (in_bundle, title)), ...]."""
    keys = {offer.title_key}
    if offer.is_bundle:
        keys |= {search_key(item.title) for item in offer.bundle_items.all()}
    candidates = _active(Listing.Library.BUY).filter(title_key__in=keys - {""}).exclude(owner_id=offer.owner_id)
    return [(wish, found) for wish in candidates if (found := match(wish, offer))]


def offers_for(wish: Listing):
    """ACTIVE books / bundles for sale (by others) that answer this wish: [(offer, (in_bundle, title)), ...]."""
    key = search_key(wish.title)
    if not key:
        return []
    # title match, or a bundle whose search text has the key between separators (a book inside it; checked by match)
    candidates = (
        _active(Listing.Library.SELL)
        .filter(Q(title_key=key) | Q(is_bundle=True, search_text__contains=f"|{key}|"))
        .exclude(owner_id=wish.owner_id)
        .prefetch_related("bundle_items")
    )
    return [(offer, found) for offer in candidates if (found := match(wish, offer))]


def _save(pairs, existing) -> list[WishlistAlert]:
    """pairs: [(wish, offer, (in_bundle, title))]; existing: {(wish_id, offer_id): alert}. Returns the new alerts."""
    created = []
    for wish, offer, (in_bundle, title) in pairs:
        alert = existing.pop((wish.id, offer.id), None)
        if alert is None:
            created.append(
                WishlistAlert.objects.create(
                    user_id=wish.owner_id, wish=wish, listing=offer, in_bundle=in_bundle, matched_title=title
                )
            )
        elif (alert.in_bundle, alert.matched_title) != (in_bundle, title):
            alert.in_bundle, alert.matched_title = in_bundle, title
            alert.save(update_fields=["in_bundle", "matched_title"])
    WishlistAlert.objects.filter(id__in=[a.id for a in existing.values()]).delete()  # no longer a match
    return created


@transaction.atomic
def sync_listing(listing: Listing) -> list[WishlistAlert]:
    """Work out the alerts of one listing again (after create / edit / close / reopen). Returns the new ones."""
    if listing.library == Listing.Library.SELL:
        existing = {(a.wish_id, a.listing_id): a for a in WishlistAlert.objects.filter(listing=listing)}
        pairs = [(wish, listing, found) for wish, found in wishes_for(listing)] if _is_active(listing) else []
    else:
        existing = {(a.wish_id, a.listing_id): a for a in WishlistAlert.objects.filter(wish=listing)}
        pairs = [(listing, offer, found) for offer, found in offers_for(listing)] if _is_active(listing) else []
    created = _save(pairs, existing)
    broadcast(created)
    return created


def _is_active(listing):
    return listing.status == Listing.Status.ACTIVE


def rebuild_all() -> int:
    """Alerts for every wish already in the database (demo data, the live site's existing books). Returns the count."""
    count = 0
    for wish in _active(Listing.Library.BUY):
        count += len(sync_listing(wish))
    return count


def visible(user):
    """The user's alerts whose two books are still ACTIVE and that they haven't deleted (newest first)."""
    return (
        WishlistAlert.objects.filter(
            user=user,
            dismissed_at__isnull=True,
            wish__status=Listing.Status.ACTIVE,
            listing__status=Listing.Status.ACTIVE,
        )
        .select_related("wish", "listing__owner")
        .prefetch_related(
            "listing__photos", "listing__bundle_items", "listing__genres", "listing__owner__pickup_cities"
        )
    )


def unseen_count(user) -> int:
    return visible(user).filter(seen_at__isnull=True).count()


def broadcast(alerts: list[WishlistAlert]) -> None:
    """After commit, push each new alert to its user's browser: {"type": "alert", "alert": {...}, "unseen_count"}."""
    if not alerts:
        return
    from asgiref.sync import async_to_sync
    from channels.layers import get_channel_layer

    from chat.services import user_group

    from .serializers import WishlistAlertSerializer  # avoid import cycle

    def send():
        layer = get_channel_layer()
        if layer is None:
            return
        for alert in alerts:
            alert = visible(alert.user).filter(id=alert.id).first()
            if alert is None:
                continue
            async_to_sync(layer.group_send)(
                user_group(alert.user_id),
                {
                    "type": "alert.new",
                    "alert": WishlistAlertSerializer(alert).data,
                    "unseen_count": unseen_count(alert.user),
                },
            )

    transaction.on_commit(send)
