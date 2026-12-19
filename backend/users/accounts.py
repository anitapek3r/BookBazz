"""Business logic of accounts: sessions, password, email address, deleting an account, downloading its data."""

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from rest_framework_simplejwt.token_blacklist.models import OutstandingToken

from . import mail


def close_live_connections(user_id) -> None:
    """Close the account's open chat connections; its browsers must log in again."""
    from chat.services import user_group

    def send():
        layer = get_channel_layer()
        if layer is not None:
            async_to_sync(layer.group_send)(user_group(user_id), {"type": "session.ended"})

    transaction.on_commit(send)


def end_sessions(user) -> None:
    """Log the account out on every device: no token made before this works any more."""
    user.session_version += 1
    user.save(update_fields=["session_version"])
    close_live_connections(user.pk)


@transaction.atomic
def set_password(user, password) -> None:
    user.set_password(password)
    user.save(update_fields=["password"])
    end_sessions(user)
    mail.send_password_changed(user)


def accept_terms(user) -> None:
    user.terms_version = settings.TERMS_VERSION
    user.terms_accepted_at = timezone.now()
    user.save(update_fields=["terms_version", "terms_accepted_at"])


def confirm_email(user) -> None:
    if user.email_confirmed_at is None:
        user.email_confirmed_at = timezone.now()
        user.save(update_fields=["email_confirmed_at"])


@transaction.atomic
def change_email(user, new_email) -> None:
    old = user.email
    user.email = new_email
    user.email_confirmed_at = timezone.now()  # the link was opened from the new inbox
    user.save(update_fields=["email", "email_confirmed_at"])
    end_sessions(user)
    mail.send_email_changed(user, old)


@transaction.atomic
def delete_account(user) -> None:
    """
    Erase the account with its books, photos, wishlist, alerts and every message it wrote. The people it chatted with
    keep their own messages, next to "Deleted user"; notes about trades carry names, so those go too.
    """
    from chat.models import Conversation, Message

    chats = list(Conversation.objects.filter(participants__user=user).values_list("pk", flat=True))
    in_chats = Message.objects.filter(conversation__in=chats)
    in_chats.filter(sender=user).delete()
    in_chats.exclude(kind__in=[Message.Kind.TEXT, Message.Kind.IMAGE]).delete()
    OutstandingToken.objects.filter(user=user).delete()
    close_live_connections(user.pk)
    get_user_model().objects.get(pk=user.pk).delete()
    Conversation.objects.filter(pk__in=chats, participants__isnull=True).delete()


def export_data(user) -> dict:
    """Everything the account put into BookBazz (its own side of the chats only)."""
    from books.models import Listing
    from chat.models import Message
    from safety.models import Block, Report

    listings = Listing.objects.filter(owner=user).prefetch_related("genres", "photos", "bundle_items", "translations")
    return {
        "exported_at": timezone.now(),
        "account": {
            "email": user.email,
            "email_confirmed_at": user.email_confirmed_at,
            "display_name": user.display_name,
            "gender": user.gender,
            "language": user.language,
            "date_joined": user.date_joined,
            "terms_version": user.terms_version,
            "terms_accepted_at": user.terms_accepted_at,
        },
        "pickup_cities": list(user.pickup_cities.values("name", "full_name", "latitude", "longitude")),
        "listings": [
            {
                "library": x.library,
                "status": x.status,
                "title": x.title,
                "author": x.author,
                "language": x.language,
                "other_languages": [
                    {"language": t.language, "title": t.title, "author": t.author} for t in x.translations.all()
                ],
                "books_in_bundle": [{"title": i.title, "author": i.author} for i in x.bundle_items.all()],
                "genres": [g.name for g in x.genres.all()],
                "condition": x.condition,
                "price": x.price,
                "final_price": x.final_price,
                "details": x.details,
                "isbn": x.isbn,
                "photos": [p.image.url for p in x.photos.all()],
                "created_at": x.created_at,
                "closed_at": x.closed_at,
            }
            for x in listings
        ],
        "messages_sent": [
            {
                "chat": m.conversation_id,
                "sent_at": m.created_at,
                "text": m.text,
                "photo": m.image.url if m.image else None,
            }
            for m in Message.objects.filter(sender=user)
        ],
        "blocked_users": list(Block.objects.filter(blocker=user).values("blocked__display_name", "created_at")),
        "reports_sent": list(Report.objects.filter(reporter=user).values("kind", "reason", "details", "created_at")),
    }
