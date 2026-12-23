from django.utils.translation import gettext as _
from rest_framework import serializers

from books.models import Listing
from users.pictures import picture_url

from .models import Conversation, Message, TradeRequest

MAX_IMAGE_MB = 5
MAX_TEXT_LENGTH = 2000


def user_summary(user):
    # gender: so Hebrew can write "Noa declined" / "the seller is choosing" with the right verb form
    if not user:
        return None
    return {
        "id": user.id,
        "display_name": user.display_name,
        "gender": user.gender,
        "picture": picture_url(user),
    }


class MessageSerializer(serializers.ModelSerializer):
    sender = serializers.SerializerMethodField()
    image = serializers.SerializerMethodField()

    class Meta:
        model = Message
        fields = ("id", "conversation", "sender", "kind", "text", "image", "payload", "created_at")

    def get_sender(self, obj):
        return user_summary(obj.sender)

    def get_image(self, obj):
        # Storage URL: "/media/..." locally (frontend prefixes the API host), full https URL on Cloudinary.
        return obj.image.url if obj.image else None


class SendMessageSerializer(serializers.Serializer):
    text = serializers.CharField(required=False, allow_blank=True, max_length=MAX_TEXT_LENGTH, trim_whitespace=True)
    image = serializers.ImageField(required=False)

    def validate_image(self, image):
        if image.size > MAX_IMAGE_MB * 1024 * 1024:
            raise serializers.ValidationError(_("Photos must be at most {mb} MB.").format(mb=MAX_IMAGE_MB))
        return image

    def validate(self, attrs):
        if not attrs.get("text") and not attrs.get("image"):
            raise serializers.ValidationError(_("Write a message or attach a photo."))
        return attrs


class TradeSerializer(serializers.ModelSerializer):
    """Current state of a trade. `waiting_for` = id of the user who must act next (null when finished)."""

    buyer = serializers.SerializerMethodField()
    seller = serializers.SerializerMethodField()
    waiting_for = serializers.IntegerField(source="waiting_for_id", read_only=True)
    is_open = serializers.BooleanField(read_only=True)
    seller_listing = serializers.SerializerMethodField()
    matches = serializers.SerializerMethodField()
    selected_listing = serializers.SerializerMethodField()

    class Meta:
        model = TradeRequest
        fields = (
            "id",
            "conversation",
            "status",
            "is_open",
            "waiting_for",
            "initiator",
            "buyer",
            "seller",
            "seller_listing",
            "matches",
            "selected_listing",
            "created_at",
            "updated_at",
        )

    def get_buyer(self, obj):
        return user_summary(obj.buyer)

    def get_seller(self, obj):
        return user_summary(obj.seller)

    def get_seller_listing(self, obj):
        from .trades import listing_summary

        return listing_summary(obj.seller_listing)

    def _with_details(self, obj, listing):
        from .trades import listing_summary

        summary = listing_summary(listing)
        if summary is not None:
            summary.update(obj.match_details.get(str(listing.id), {"in_bundle": False, "matched_titles": []}))
        return summary

    def get_matches(self, obj):
        return [self._with_details(obj, m) for m in obj.matched_listings.all()]

    def get_selected_listing(self, obj):
        return self._with_details(obj, obj.selected_listing)


class TradeAnswerSerializer(serializers.Serializer):
    accept = serializers.BooleanField()


class TradeConfirmSerializer(serializers.Serializer):
    approve = serializers.BooleanField()


class TradeSelectSerializer(serializers.Serializer):
    listing_id = serializers.IntegerField()


class StartConversationSerializer(serializers.Serializer):
    listing_id = serializers.PrimaryKeyRelatedField(queryset=Listing.objects.all(), source="listing")


class ConversationSerializer(serializers.ModelSerializer):
    """
    Expects the queryset from views.conversations_for(user): annotated with `unread_count` and
    `last_message_id`, plus a `last_messages` dict in the context ({id: Message}).
    """

    other_user = serializers.SerializerMethodField()
    listing = serializers.SerializerMethodField()
    my_role = serializers.SerializerMethodField()
    last_message = serializers.SerializerMethodField()
    unread_count = serializers.IntegerField(read_only=True, default=0)
    active_trade = serializers.SerializerMethodField()
    can_message = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = (
            "id",
            "other_user",
            "listing",
            "my_role",
            "last_message",
            "unread_count",
            "active_trade",
            "can_message",
            "created_at",
            "last_message_at",
        )

    def _me(self):
        return self.context["request"].user

    def get_other_user(self, obj):
        return user_summary(obj.other_user(self._me()))

    def get_can_message(self, obj) -> bool:
        """False: the other account is gone or suspended, or one of the two blocked the other."""
        other = obj.other_user(self._me())
        return other is not None and other.is_active and other.id not in self.context.get("blocked_pairs", ())

    def get_listing(self, obj):
        listing = obj.listing
        if listing is None:
            return None  # the listing was deleted; the chat stays, TRADE is disabled
        return {
            "id": listing.id,
            "title": listing.title,
            "price": str(listing.price),
            "status": listing.status,
            "is_bundle": listing.is_bundle,
            "owner_id": listing.owner_id,
            "cover_photo": listing.cover_image(),
        }

    def get_active_trade(self, obj):
        """The open trade in this chat (at most one), or null. Uses the `open_trades` prefetch."""
        trades = getattr(obj, "open_trades", None)
        if trades is None:
            trades = list(obj.trades.filter(status__in=TradeRequest.OPEN_STATUSES))
        return TradeSerializer(trades[0]).data if trades else None

    def get_my_role(self, obj):
        if obj.listing is None:
            return None
        return "SELLER" if obj.listing.owner_id == self._me().id else "BUYER"

    def get_last_message(self, obj):
        message = self.context.get("last_messages", {}).get(getattr(obj, "last_message_id", None))
        if message is None:
            return None
        preview = message.text[:80] if message.text else ("📷 Photo" if message.image else "")
        return {
            "id": message.id,
            "kind": message.kind,
            "preview": preview,
            "payload": message.payload or None,  # lets the browser show trade notes in the reader's language
            "sender_id": message.sender_id,
            "created_at": message.created_at,
        }
