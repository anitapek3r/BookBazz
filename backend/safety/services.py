"""Blocking, reporting and what moderators can do. Who sees which books: Listing.objects.visible_to (books/models)."""

from contextlib import suppress

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import Block, Report


def blocked_by(user):
    """Ids of the users who blocked `user` (a subquery)."""
    return Block.objects.filter(blocked=user).values("blocker")


def blocked_pairs(user) -> set[int]:
    """Ids of everyone `user` blocked or was blocked by."""
    made = Block.objects.filter(blocker=user).values_list("blocked_id", flat=True)
    received = Block.objects.filter(blocked=user).values_list("blocker_id", flat=True)
    return {*made, *received}


def is_blocked(a_id, b_id) -> bool:
    """In either direction."""
    return (
        Block.objects.filter(blocker_id=a_id, blocked_id=b_id).exists()
        or Block.objects.filter(blocker_id=b_id, blocked_id=a_id).exists()
    )


@transaction.atomic
def block(blocker, blocked) -> None:
    from chat.trades import TradeError, cancel, open_trades_between

    Block.objects.get_or_create(blocker=blocker, blocked=blocked)
    for trade in open_trades_between(blocker, blocked):
        with suppress(TradeError):  # it was finished a moment ago
            cancel(trade, blocker)


def unblock(blocker, blocked_id) -> None:
    Block.objects.filter(blocker=blocker, blocked_id=blocked_id).delete()


# --------------------------------------------------------------------------- reports


def report(reporter, *, kind, target, reason, details="") -> Report:
    """`target`: a Listing, Message or User (checked by the serializer). Reporting it again updates the open report."""
    links = {"listing": None, "message": None}
    if kind == Report.Kind.LISTING:
        reported, links["listing"] = target.owner, target
        snapshot = {
            "title": target.title,
            "author": target.author,
            "details": target.details,
            "price": str(target.price),
            "photos": [p.image.url for p in target.photos.all()],
        }
    elif kind == Report.Kind.MESSAGE:
        reported, links["message"] = target.sender, target
        snapshot = {
            "chat": target.conversation_id,
            "text": target.text,
            "photo": target.image.url if target.image else None,
            "sent_at": target.created_at.isoformat(),
        }
    else:
        reported, snapshot = target, {}
    snapshot["user"] = reported.display_name
    saved, created = Report.objects.update_or_create(
        reporter=reporter,
        kind=kind,
        reported_user=reported,
        **links,
        status=Report.Status.OPEN,
        defaults={"reason": reason, "details": details, "snapshot": snapshot},
    )
    if created and settings.MODERATION_EMAIL:
        from users import mail

        mail.send_new_report(saved)
    return saved


# --------------------------------------------------------------------------- moderators


@transaction.atomic
def hide_listing(listing) -> None:
    """Take a listing off the site. Its owner still sees it, marked as removed, and can only delete it."""
    from books import alerts
    from books.models import Listing
    from users import mail

    if listing.status == Listing.Status.HIDDEN:
        return
    listing.status = Listing.Status.HIDDEN
    listing.save(update_fields=["status", "updated_at"])
    alerts.sync_listing(listing)
    mail.send_listing_hidden(listing)


@transaction.atomic
def suspend_account(user) -> None:
    """The account can't log in, and its books disappear from the site (visible_to) until it is active again."""
    from users import accounts, mail

    if not user.is_active:
        return
    user.is_active = False
    user.save(update_fields=["is_active"])
    accounts.end_sessions(user)
    mail.send_account_suspended(user)


def close_report(saved: Report, moderator, status) -> None:
    saved.status = status
    saved.handled_at = timezone.now()
    saved.handled_by = moderator
    saved.save(update_fields=["status", "handled_at", "handled_by"])
