"""
TRADE workflow business logic (CLAUDE.md section 6). Every transition:
  1. locks the trade row and checks WHO is acting and the CURRENT status,
  2. updates the trade,
  3. posts a chat message (broadcast live to both users),
  4. broadcasts the new trade state, so open screens update their buttons.
Views stay thin; all rules live here and are unit-tested.
"""

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils.translation import gettext as _

from books import wishes
from books.models import Listing
from books.text import search_key

from . import services
from .models import Conversation, Message, TradeRequest


class TradeError(Exception):
    """A trade action that isn't allowed right now (returned as HTTP 400)."""


class NotYourTurn(TradeError):
    """The user is in the chat but it isn't their move (returned as HTTP 403)."""


# --------------------------------------------------------------------------- matching


def trade_event(what: str, who=None, **values) -> dict:
    """What happened, as data, next to the English `text`: each reader's browser writes the sentence in its own
    language from this (the two people in a chat may use different site languages). `who` = the user the sentence
    is about ({name}); their gender picks the Hebrew verb form ("Noa declined" = דחתה, "Daniel declined" = דחה)."""
    if who is not None:
        values = {"name": who.display_name, "gender": who.gender, **values}
    return {"event": what, "values": values}


def normalize_title(title: str) -> str:
    """'  The   Hobbit ' -> 'thehobbit': capitals, accents, spaces and symbols ignored (books/text.py), so a wishlist
    "Harry Potter and the Sorcerer's Stone" matches "Harry Potter and the Sorcerers Stone"."""
    return search_key(title)


def find_matches(buyer, seller) -> list[tuple[Listing, dict]]:
    """
    The buyer's ACTIVE Selling-library listings that the seller wants (seller's ACTIVE Buying library / wishlist).
    Returns [(listing, details)], where details = {"in_bundle": bool, "matched_titles": [...]}.

    What counts as wanted is decided in books/wishes.py, the same as for wishlist alerts: the right title, author and
    one of the languages the seller chose.
      single book  ↔ wished single book
      bundle       ↔ wished bundle          same series name
      bundle       ↔ wished single book     that book is INSIDE the bundle → "match found in bundle"
                                            (the whole bundle is offered: bundles can't be split)
    """
    wished = list(
        Listing.objects.filter(
            owner=seller, library=Listing.Library.BUY, status=Listing.Status.ACTIVE
        ).prefetch_related("translations")
    )
    offered = (
        Listing.objects.filter(owner=buyer, library=Listing.Library.SELL, status=Listing.Status.ACTIVE)
        .prefetch_related("photos", "bundle_items")
        .order_by("title", "id")
    )
    matches = []
    for listing in offered:
        found = [answer for wish in wished if (answer := wishes.answers(wish, listing))]
        if not found:
            continue
        if any(not in_bundle for in_bundle, _title in found):
            matches.append((listing, {"in_bundle": False, "matched_titles": [listing.title.strip()]}))
            continue
        wanted = {title for _in_bundle, title in found}
        inside = [item.title.strip() for item in listing.bundle_items.all() if item.title in wanted]
        matches.append((listing, {"in_bundle": True, "matched_titles": inside}))
    return matches


def match_label(listing, details) -> str:
    """Human-readable line for the chat, e.g. '“The Lord of the Rings” (bundle) — contains “The Two Towers”'."""
    if details.get("in_bundle"):
        inner = ", ".join(f"“{t}”" for t in details["matched_titles"])
        return f"“{listing.title}” (bundle) — contains {inner}"
    return f"“{listing.title}”" + (" (bundle)" if listing.is_bundle else "")


def listing_summary(listing):
    if listing is None:
        return None
    return {
        "id": listing.id,
        "title": listing.title,
        "author": listing.author,
        "is_bundle": listing.is_bundle,
        "condition": listing.condition,
        "price": str(listing.price),
        "status": listing.status,
        "owner_id": listing.owner_id,
        "cover_photo": listing.cover_image(),
    }


# --------------------------------------------------------------------------- helpers


def _broadcast_trade(trade: TradeRequest) -> None:
    from .serializers import TradeSerializer  # avoid import cycle

    data = TradeSerializer(trade).data
    user_ids = [trade.buyer_id, trade.seller_id]

    def send():
        layer = get_channel_layer()
        if layer is None:
            return
        for uid in user_ids:
            async_to_sync(layer.group_send)(
                services.user_group(uid),
                {"type": "chat.trade", "conversation_id": trade.conversation_id, "trade": data},
            )

    transaction.on_commit(send)


def _done_by(trade: TradeRequest, user) -> None:
    """The user who made this move has seen its message: don't count it as unread for them."""
    services.mark_read(trade.conversation, user)


def _locked(trade: TradeRequest) -> TradeRequest:
    """Re-read the trade with a row lock, so two clicks at once can't both succeed.

    of=("self",) locks only the trade row: PostgreSQL refuses FOR UPDATE on the nullable side of the outer join
    that select_related("seller_listing") needs (SQLite ignores row locks, so only PostgreSQL catches this).
    """
    return (
        TradeRequest.objects.select_for_update(of=("self",))
        .select_related("buyer", "seller", "initiator", "conversation", "seller_listing")
        .get(pk=trade.pk)
    )


def _require(trade: TradeRequest, user, *, status: str, actor_id: int, who: str) -> None:
    if user.id not in (trade.buyer_id, trade.seller_id):
        raise TradeError(_("You are not part of this trade."))
    if trade.status != status:
        raise TradeError(_("This trade is no longer waiting for that step."))
    if user.id != actor_id:
        raise NotYourTurn(f"Only the {who} can do this.")


def open_trades_between(a, b):
    return TradeRequest.objects.filter(status__in=TradeRequest.OPEN_STATUSES).filter(
        Q(buyer=a, seller=b) | Q(buyer=b, seller=a)
    )


def _require_for_sale(*listings) -> None:
    """Both books must still be for sale: one may have been sold or deleted since the trade started."""
    for listing in listings:
        if listing is None:
            raise TradeError(_("A book in this trade was deleted, so it can't go on. Cancel the trade."))
        if listing.status != Listing.Status.ACTIVE:
            raise TradeError(
                _("“{title}” is no longer for sale, so this trade can't go on. Cancel the trade.").format(
                    title=listing.title
                )
            )


# --------------------------------------------------------------------------- transitions


@transaction.atomic
def start_trade(conversation: Conversation, user) -> TradeRequest:
    """Step 1: buyer OR seller presses TRADE. The other participant gets a Yes / No prompt."""
    listing = conversation.listing
    if listing is None:
        raise TradeError(_("Trading isn't available: the book this chat was about has been deleted."))
    if listing.status != Listing.Status.ACTIVE:
        raise TradeError(_("Trading isn't available: this book is no longer for sale."))

    participant_ids = set(conversation.participants.values_list("user_id", flat=True))
    if user.id not in participant_ids:
        raise TradeError(_("You are not part of this chat."))
    try:
        services.check_can_talk(conversation, user)
    except services.ChatError as e:
        raise TradeError(str(e)) from e
    seller_id = listing.owner_id
    buyer_id = next(uid for uid in participant_ids if uid != seller_id)

    if conversation.trades.filter(status__in=TradeRequest.OPEN_STATUSES).exists():
        raise TradeError(_("There is already an open trade request in this chat."))
    try:
        with transaction.atomic():
            trade = TradeRequest.objects.create(
                conversation=conversation,
                initiator=user,
                buyer_id=buyer_id,
                seller_id=seller_id,
                seller_listing=listing,
            )
    except IntegrityError:  # two TRADE clicks at the same moment
        raise TradeError(_("There is already an open trade request in this chat.")) from None

    services.post_message(
        conversation,
        user,
        kind=Message.Kind.TRADE_REQUEST,
        text=f"{user.display_name} wants to trade for “{listing.title}”. Do you accept?",
        payload={
            "trade_id": trade.id,
            "recipient_id": trade.recipient_id,
            **trade_event("request", user, title=listing.title),
        },
    )
    _done_by(trade, user)
    _broadcast_trade(trade)
    return trade


@transaction.atomic
def respond(trade: TradeRequest, user, accept: bool) -> TradeRequest:
    """Step 2: the recipient answers Yes (→ matching) or No (→ declined)."""
    trade = _locked(trade)
    _require(trade, user, status=TradeRequest.Status.PENDING, actor_id=trade.recipient_id, who="person who was asked")
    conversation = trade.conversation

    if not accept:
        trade.status = TradeRequest.Status.DECLINED
        trade.save(update_fields=["status", "updated_at"])
        services.post_system_message(
            conversation,
            f"{user.display_name} declined the trade request.",
            payload={"trade_id": trade.id, **trade_event("declined", user)},
        )
        _done_by(trade, user)
        _broadcast_trade(trade)
        return trade

    _require_for_sale(trade.seller_listing)
    matches = find_matches(trade.buyer, trade.seller)
    if not matches:
        trade.status = TradeRequest.Status.CANCELLED
        trade.save(update_fields=["status", "updated_at"])
        services.post_system_message(
            conversation,
            f"No matching books found: none of {trade.buyer.display_name}'s books for sale "
            f"are on {trade.seller.display_name}'s wishlist.",
            payload={
                "trade_id": trade.id,
                **trade_event("no_matches", buyer=trade.buyer.display_name, seller=trade.seller.display_name),
            },
        )
        _done_by(trade, user)
        _broadcast_trade(trade)
        return trade

    trade.status = TradeRequest.Status.MATCHING
    trade.match_details = {str(listing.id): details for listing, details in matches}
    trade.save(update_fields=["status", "match_details", "updated_at"])
    trade.matched_listings.set([listing for listing, _ in matches])

    count = "1 match" if len(matches) == 1 else f"{len(matches)} matches"
    in_bundles = sum(1 for _, d in matches if d["in_bundle"])
    bundle_note = ""
    if in_bundles:
        bundle_note = " (match found in a bundle)" if in_bundles == 1 else f" ({in_bundles} found in bundles)"
    lines = "\n".join(f"• {match_label(listing, details)}" for listing, details in matches)
    services.post_system_message(
        conversation,
        f"{user.display_name} accepted! {count} found{bundle_note}:\n{lines}\n"
        f"{trade.seller.display_name}, choose the one you want.",
        kind=Message.Kind.TRADE_MATCHES,
        payload={
            "trade_id": trade.id,
            "matches": [{**listing_summary(listing), **details} for listing, details in matches],
            **trade_event("matches", user, seller=trade.seller.display_name, count=len(matches)),
        },
    )
    _done_by(trade, user)
    _broadcast_trade(trade)
    return trade


@transaction.atomic
def select_book(trade: TradeRequest, user, listing_id: int) -> TradeRequest:
    """Step 3: the seller picks one of the matched books → the buyer must confirm."""
    trade = _locked(trade)
    _require(trade, user, status=TradeRequest.Status.MATCHING, actor_id=trade.seller_id, who="seller")

    _require_for_sale(trade.seller_listing)
    listing = trade.matched_listings.filter(pk=listing_id).prefetch_related("photos").first()
    if listing is None:
        raise TradeError(_("Choose one of the matched books."))
    if listing.status != Listing.Status.ACTIVE:
        raise TradeError(_("That book is no longer available. Choose another one."))

    trade.selected_listing = listing
    trade.status = TradeRequest.Status.AWAITING_BUYER
    trade.save(update_fields=["selected_listing", "status", "updated_at"])
    details = trade.match_details.get(str(listing.id), {"in_bundle": False, "matched_titles": [listing.title]})
    services.post_message(
        trade.conversation,
        user,
        kind=Message.Kind.TRADE_SELECTION,
        text=f"{user.display_name} chose {match_label(listing, details)}. "
        f"{trade.buyer.display_name}, do you confirm the trade?",
        payload={
            "trade_id": trade.id,
            "listing": {**listing_summary(listing), **details},
            **trade_event("selection", user, buyer=trade.buyer.display_name, title=listing.title),
        },
    )
    _done_by(trade, user)
    _broadcast_trade(trade)
    return trade


@transaction.atomic
def confirm(trade: TradeRequest, user, approve: bool) -> TradeRequest:
    """Step 4: the buyer approves (→ confirmed) or rejects (→ rejected) the seller's choice."""
    trade = _locked(trade)
    _require(trade, user, status=TradeRequest.Status.AWAITING_BUYER, actor_id=trade.buyer_id, who="buyer")

    if not approve:
        trade.status = TradeRequest.Status.REJECTED
        trade.save(update_fields=["status", "updated_at"])
        services.post_system_message(
            trade.conversation,
            f"{user.display_name} rejected the trade.",
            payload={"trade_id": trade.id, **trade_event("rejected", user)},
        )
        _done_by(trade, user)
        _broadcast_trade(trade)
        return trade

    _require_for_sale(trade.seller_listing, trade.selected_listing)
    trade.status = TradeRequest.Status.CONFIRMED
    trade.save(update_fields=["status", "updated_at"])
    seller_gives = trade.seller_listing
    buyer_gives = trade.selected_listing
    services.post_system_message(
        trade.conversation,
        f"Trade agreed! {trade.seller.display_name} gives “{seller_gives.title}” "
        f"and {trade.buyer.display_name} gives “{buyer_gives.title}”.",
        kind=Message.Kind.TRADE_CONFIRMED,
        payload={
            "trade_id": trade.id,
            "seller_gives": listing_summary(seller_gives),
            "buyer_gives": listing_summary(buyer_gives),
            **trade_event("confirmed", seller=trade.seller.display_name, buyer=trade.buyer.display_name),
        },
    )
    _done_by(trade, user)
    _broadcast_trade(trade)
    return trade


@transaction.atomic
def cancel(trade: TradeRequest, user) -> TradeRequest:
    """Either participant can withdraw an open trade (so a chat never gets stuck)."""
    trade = _locked(trade)
    if user.id not in (trade.buyer_id, trade.seller_id):
        raise TradeError(_("You are not part of this trade."))
    if not trade.is_open:
        raise TradeError(_("This trade is already finished."))
    trade.status = TradeRequest.Status.CANCELLED
    trade.save(update_fields=["status", "updated_at"])
    services.post_system_message(
        trade.conversation,
        f"{user.display_name} cancelled the trade request.",
        payload={"trade_id": trade.id, **trade_event("cancelled", user)},
    )
    _done_by(trade, user)
    _broadcast_trade(trade)
    return trade
