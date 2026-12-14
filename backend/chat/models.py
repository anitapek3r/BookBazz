from django.conf import settings
from django.db import models
from django.utils import timezone


class Conversation(models.Model):
    """A private chat between two users, usually started from a Market listing."""

    listing = models.ForeignKey(
        "books.Listing", on_delete=models.SET_NULL, null=True, blank=True, related_name="conversations"
    )
    users = models.ManyToManyField(settings.AUTH_USER_MODEL, through="Participant", related_name="conversations")
    created_at = models.DateTimeField(auto_now_add=True)
    last_message_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-last_message_at"]

    def __str__(self):
        return f"Conversation {self.pk}"

    def other_user(self, user):
        return next((p.user for p in self.participants.all() if p.user_id != user.id), None)

    @property
    def seller_id(self):
        """The listing's owner is the seller; the other participant is the buyer."""
        return self.listing.owner_id if self.listing else None


class Participant(models.Model):
    """A user's membership in a conversation, with their private per-chat state."""

    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="participants")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="chat_participations")
    # "Delete chat" hides it for this user only and clears the history they see.
    # A new message in the chat makes it visible again (showing only messages after `cleared_at`).
    hidden = models.BooleanField(default=False)
    cleared_at = models.DateTimeField(null=True, blank=True)
    last_read_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["conversation", "user"], name="unique_participant")]

    def __str__(self):
        return f"{self.user} in {self.conversation_id}"


def message_image_path(instance, filename):
    return f"chat/{instance.conversation_id}/{filename}"


class Message(models.Model):
    class Kind(models.TextChoices):
        TEXT = "TEXT", "Text"
        IMAGE = "IMAGE", "Image"
        SYSTEM = "SYSTEM", "System"
        # TRADE workflow (Step 8)
        TRADE_REQUEST = "TRADE_REQUEST", "Trade request"
        TRADE_MATCHES = "TRADE_MATCHES", "Trade matches"
        TRADE_SELECTION = "TRADE_SELECTION", "Trade selection"
        TRADE_CONFIRMED = "TRADE_CONFIRMED", "Trade confirmed"

    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(  # null for system messages
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="messages"
    )
    kind = models.CharField(max_length=16, choices=Kind.choices, default=Kind.TEXT)
    text = models.TextField(blank=True)
    image = models.ImageField(upload_to=message_image_path, blank=True)
    payload = models.JSONField(default=dict, blank=True)  # extra data for trade messages
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self):
        return f"{self.kind} #{self.pk} in {self.conversation_id}"


class TradeRequest(models.Model):
    """
    The TRADE workflow (see CLAUDE.md section 6):

    PENDING --No--> DECLINED
    PENDING --Yes--> (no matches) CANCELLED
    PENDING --Yes--> MATCHING --seller picks a book--> AWAITING_BUYER --buyer approves--> CONFIRMED
                                                                      --buyer rejects--> REJECTED
    Any open state --cancel--> CANCELLED
    """

    class Status(models.TextChoices):
        PENDING = "PENDING", "Waiting for an answer"
        DECLINED = "DECLINED", "Declined"
        MATCHING = "MATCHING", "Seller is choosing a book"
        AWAITING_BUYER = "AWAITING_BUYER", "Waiting for the buyer to confirm"
        CONFIRMED = "CONFIRMED", "Confirmed"
        REJECTED = "REJECTED", "Rejected by the buyer"
        CANCELLED = "CANCELLED", "Cancelled"

    OPEN_STATUSES = (Status.PENDING, Status.MATCHING, Status.AWAITING_BUYER)

    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="trades")
    initiator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    buyer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    seller = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    # What the seller gives: the listing the chat is about (snapshot, in case it changes later).
    seller_listing = models.ForeignKey(
        "books.Listing", on_delete=models.SET_NULL, null=True, related_name="+"
    )
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    # The buyer's books that the seller wants (buyer's Selling library ∩ seller's wishlist), fixed at "Yes" time.
    matched_listings = models.ManyToManyField("books.Listing", blank=True, related_name="+")
    # Why each listing matched, fixed at "Yes" time: {"<listing id>": {"in_bundle": bool, "matched_titles": [...]}}
    match_details = models.JSONField(default=dict, blank=True)
    # What the buyer gives: the book the seller picked.
    selected_listing = models.ForeignKey(
        "books.Listing", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            # At most one open trade per chat, enforced by the database too.
            models.UniqueConstraint(
                fields=["conversation"],
                condition=models.Q(status__in=["PENDING", "MATCHING", "AWAITING_BUYER"]),
                name="one_open_trade_per_conversation",
            )
        ]

    def __str__(self):
        return f"Trade {self.pk} ({self.status}) in conversation {self.conversation_id}"

    @property
    def is_open(self):
        return self.status in self.OPEN_STATUSES

    @property
    def recipient_id(self):
        """The participant who must answer the initial request."""
        return self.seller_id if self.initiator_id == self.buyer_id else self.buyer_id

    @property
    def waiting_for_id(self):
        """Whose turn it is (the frontend shows buttons only to this user)."""
        return {
            self.Status.PENDING: self.recipient_id,
            self.Status.MATCHING: self.seller_id,
            self.Status.AWAITING_BUYER: self.buyer_id,
        }.get(self.status)
