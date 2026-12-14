from rest_framework import serializers

from books.models import Listing

from .models import Conversation, Message

MAX_IMAGE_MB = 5
MAX_TEXT_LENGTH = 2000


def user_summary(user):
    return {"id": user.id, "display_name": user.display_name} if user else None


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
            raise serializers.ValidationError(f"Photos must be at most {MAX_IMAGE_MB} MB.")
        return image

    def validate(self, attrs):
        if not attrs.get("text") and not attrs.get("image"):
            raise serializers.ValidationError("Write a message or attach a photo.")
        return attrs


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

    class Meta:
        model = Conversation
        fields = ("id", "other_user", "listing", "my_role", "last_message", "unread_count", "created_at", "last_message_at")

    def _me(self):
        return self.context["request"].user

    def get_other_user(self, obj):
        return user_summary(obj.other_user(self._me()))

    def get_listing(self, obj):
        listing = obj.listing
        if listing is None:
            return None  # the listing was deleted; the chat stays, TRADE is disabled
        photos = list(listing.photos.all())
        return {
            "id": listing.id,
            "title": listing.title,
            "price": str(listing.price),
            "status": listing.status,
            "is_bundle": listing.is_bundle,
            "owner_id": listing.owner_id,
            "cover_photo": photos[0].image.url if photos else None,
        }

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
            "sender_id": message.sender_id,
            "created_at": message.created_at,
        }
