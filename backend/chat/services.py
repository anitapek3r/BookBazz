"""Chat business logic: starting conversations, sending messages, hiding chats, realtime broadcast."""

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from books.models import Listing
from safety.services import is_blocked

from .models import Conversation, Message, Participant


class ChatError(Exception):
    """A chat action that isn't allowed (shown to the user as a 400 error)."""


def user_group(user_id) -> str:
    """Every logged-in browser tab joins its user's group; we push new messages there."""
    return f"user_{user_id}"


def broadcast_message(message: Message) -> None:
    """After the DB transaction commits, push the message to both participants' WebSocket groups."""
    from .serializers import MessageSerializer  # avoid import cycle

    data = MessageSerializer(message).data
    user_ids = list(message.conversation.participants.values_list("user_id", flat=True))

    def send():
        layer = get_channel_layer()
        if layer is None:
            return
        for uid in user_ids:
            async_to_sync(layer.group_send)(
                user_group(uid),
                {"type": "chat.message", "conversation_id": message.conversation_id, "message": data},
            )

    transaction.on_commit(send)


def check_can_talk(conversation: Conversation, user) -> None:
    """Raises ChatError if the other side left, is suspended, or one of the two blocked the other."""
    other = conversation.other_user(user)
    if other is None or not other.is_active:
        raise ChatError(_("This account is no longer on BookBazz."))
    if is_blocked(user.id, other.id):  # the same words for both, so nobody is told they were blocked
        raise ChatError(_("You can't send messages in this chat."))


@transaction.atomic
def start_conversation(buyer, listing: Listing) -> tuple[Conversation, bool]:
    """Open (or reopen) the chat between `buyer` and the owner of an active Market listing."""
    if listing.library != Listing.Library.SELL or listing.status != Listing.Status.ACTIVE:
        raise ChatError(_("You can only message sellers about books that are for sale."))
    if listing.owner_id == buyer.id:
        raise ChatError(_("This is your own listing."))
    if not listing.owner.is_active or is_blocked(buyer.id, listing.owner_id):
        raise ChatError(_("You can only message sellers about books that are for sale."))

    existing = (
        Conversation.objects.filter(listing=listing, participants__user=buyer)
        .filter(participants__user_id=listing.owner_id)
        .first()
    )
    if existing:
        Participant.objects.filter(conversation=existing, user=buyer).update(hidden=False)
        return existing, False

    conversation = Conversation.objects.create(listing=listing)
    Participant.objects.bulk_create(
        [
            Participant(conversation=conversation, user=buyer),
            Participant(conversation=conversation, user_id=listing.owner_id),
        ]
    )
    return conversation, True


@transaction.atomic
def post_message(
    conversation: Conversation, sender, *, kind=Message.Kind.TEXT, text="", image=None, payload=None
) -> Message:
    """Save a message, bump the chat to the top of both lists, un-hide it, and broadcast it."""
    now = timezone.now()
    message = Message.objects.create(
        conversation=conversation,
        sender=sender,
        kind=kind,
        text=text,
        image=image or "",
        payload=payload or {},
        created_at=now,
    )
    Conversation.objects.filter(pk=conversation.pk).update(last_message_at=now)
    conversation.participants.update(hidden=False)
    if sender is not None:
        conversation.participants.filter(user=sender).update(last_read_at=now)
    broadcast_message(message)
    return message


def post_system_message(conversation: Conversation, text: str, *, kind=Message.Kind.SYSTEM, payload=None) -> Message:
    return post_message(conversation, None, kind=kind, text=text, payload=payload)


def hide_conversation(conversation: Conversation, user) -> None:
    """'Delete chat' for one user: hide it and clear the history they see. The other user keeps theirs."""
    now = timezone.now()
    conversation.participants.filter(user=user).update(hidden=True, cleared_at=now, last_read_at=now)


def mark_read(conversation: Conversation, user) -> None:
    conversation.participants.filter(user=user).update(last_read_at=timezone.now())
