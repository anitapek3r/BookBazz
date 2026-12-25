"""Settings of my account that need the password again: choosing a new one, and deleting the account."""

from functools import partial

from django.db import transaction
from django.db.models import Q

from books.models import ListingPhoto
from chat.models import Conversation, Message
from safety.services import close_live_connections


def change_password(user, password) -> None:
    """Login tokens are tied to the password (users/passwords.py), so this also logs out every device.
    Open chats are closed too: they checked the token only when they started."""
    user.set_password(password)
    user.save(update_fields=["password"])
    close_live_connections(user.pk)


@transaction.atomic
def delete_account(user) -> None:
    """
    Erase the account with its books, wishlist, photos and every message it wrote. The readers it chatted with keep
    their own messages, next to "Deleted user"; notes about trades have names in them, so those go too.
    """
    chats = list(Conversation.objects.filter(participants__user=user).values_list("pk", flat=True))
    in_chats = Message.objects.filter(conversation__in=chats)
    mine = in_chats.filter(sender=user)
    files = [photo.image for photo in ListingPhoto.objects.filter(listing__owner=user)]
    files += [message.image for message in mine.exclude(image="").exclude(image=None)]
    files += [user.picture] if user.picture else []

    close_live_connections(user.pk)
    mine.delete()
    in_chats.exclude(kind__in=[Message.Kind.TEXT, Message.Kind.IMAGE]).delete()
    user.delete()
    # chats nobody needs any more: the other side is gone too, or never wrote anything
    Conversation.objects.filter(Q(participants=None) | Q(messages=None), pk__in=chats).delete()
    for file in files:
        transaction.on_commit(partial(file.storage.delete, file.name), robust=True)  # robust: a failure is only logged
