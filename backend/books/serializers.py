import json
from decimal import Decimal

from django.db import transaction
from django.utils.translation import gettext as _
from rest_framework import serializers

from config.photos import PhotoField

from . import covers
from .covers import COVER_HOST
from .models import (
    MAX_BUNDLE_BOOKS,
    MAX_DETAILS,
    MAX_PHOTOS,
    MIN_PHOTOS,
    BundleItem,
    Genre,
    Listing,
    ListingPhoto,
    WishlistAlert,
    WishTranslation,
)


class GenreSerializer(serializers.ModelSerializer):
    class Meta:
        model = Genre
        fields = ("id", "name")


class ListingPhotoSerializer(serializers.ModelSerializer):
    class Meta:
        model = ListingPhoto
        fields = ("id", "image", "position")


class BundleItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = BundleItem
        fields = ("id", "title", "author", "position")
        read_only_fields = ("id", "position")


class BundleItemsField(serializers.Field):
    """
    Accepts the bundle's books as a JSON list, e.g.
    [{"title": "Harry Potter 1", "author": "J.K. Rowling"}, {"title": "Harry Potter 2"}]
    Works both in JSON bodies and as a single multipart form field (JSON string).
    """

    def to_internal_value(self, data):
        if isinstance(data, str):
            try:
                data = json.loads(data)
            except json.JSONDecodeError:
                raise serializers.ValidationError(_("Must be a JSON list of books.")) from None
        if not isinstance(data, list):
            raise serializers.ValidationError(_("Must be a list of books."))
        if len(data) > MAX_BUNDLE_BOOKS:
            raise serializers.ValidationError(_("A bundle can have at most {max} books.").format(max=MAX_BUNDLE_BOOKS))
        items = []
        for raw in data:
            if isinstance(raw, str):
                raw = {"title": raw}
            item = BundleItemSerializer(data=raw)
            item.is_valid(raise_exception=True)
            items.append(item.validated_data)
        return items

    def to_representation(self, value):
        return BundleItemSerializer(value.all(), many=True).data


class WishTranslationSerializer(serializers.ModelSerializer):
    class Meta:
        model = WishTranslation
        fields = ("language", "title", "author")


class TranslationsField(serializers.Field):
    """The other languages of a wishlist book, as a JSON list (or a JSON string in a multipart form):
    [{"language": "HE", "title": "גאווה ודעה קדומה", "author": "ג'יין אוסטן"}, {"language": "RU"}]"""

    def to_internal_value(self, data):
        if isinstance(data, str):
            try:
                data = json.loads(data)
            except json.JSONDecodeError:
                raise serializers.ValidationError(_("Must be a JSON list of languages.")) from None
        if not isinstance(data, list):
            raise serializers.ValidationError(_("Must be a JSON list of languages."))
        items = WishTranslationSerializer(data=data, many=True)
        items.is_valid(raise_exception=True)
        return items.validated_data

    def to_representation(self, value):
        return WishTranslationSerializer(value.all(), many=True).data


def owner_summary(obj):
    """The seller as shown on listings: id, name and pickup city names (prefetch owner__pickup_cities)."""
    return {
        "id": obj.owner_id,
        "display_name": obj.owner.display_name,
        "gender": obj.owner.gender,  # Hebrew grammar: "Noa sells it" = מוכרת
        "pickup_cities": [c.name for c in obj.owner.pickup_cities.all()],
    }


class ListingSerializer(serializers.ModelSerializer):
    owner = serializers.SerializerMethodField()
    cover_shown = serializers.SerializerMethodField()
    genres = serializers.PrimaryKeyRelatedField(queryset=Genre.objects.all(), many=True)
    genre_names = serializers.SlugRelatedField(source="genres", slug_field="name", many=True, read_only=True)
    photos = ListingPhotoSerializer(many=True, read_only=True)
    uploaded_photos = serializers.ListField(
        child=PhotoField(),
        write_only=True,
        required=False,
        help_text=f"{MIN_PHOTOS}-{MAX_PHOTOS} image files for books for sale, 0-{MAX_PHOTOS} for the wishlist "
        "(multipart field name: uploaded_photos)",
    )
    bundle_items = BundleItemsField(required=False)
    translations = TranslationsField(required=False)
    book_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Listing
        fields = (
            "id",
            "owner",
            "library",
            "is_bundle",
            "title",
            "author",
            "condition",
            "language",
            "translations",
            "genres",
            "genre_names",
            "price",
            "details",
            "isbn",
            "cover_url",
            "cover_shown",
            "photos",
            "uploaded_photos",
            "bundle_items",
            "book_count",
            "status",
            "final_price",
            "traded",
            "closed_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("status", "final_price", "traded", "closed_at", "created_at", "updated_at")
        # Allow hyphens/spaces in the input; they are stripped in validate_isbn.
        extra_kwargs = {
            "isbn": {"max_length": 20},
            "details": {"max_length": MAX_DETAILS},
            "condition": {"required": False},
            "price": {"required": False},
            "cover_url": {"required": False},
        }

    def get_cover_shown(self, obj):
        """cover_url as the browser should load it (books/covers.fast_url); cover_url itself is what the form sends."""
        return covers.fast_url(obj.cover_url)

    def get_owner(self, obj):
        return owner_summary(obj)

    # ------------------------------------------------------------------ validation

    def validate_genres(self, value):
        if not value:
            raise serializers.ValidationError(_("Choose at least one genre."))
        return value

    def validate_title(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError(_("Title cannot be empty."))
        return value

    def validate_author(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError(_("Author cannot be empty."))
        return value

    def validate_isbn(self, value):
        value = value.replace("-", "").replace(" ", "").upper()
        valid_last = value[-1:].isdigit() or (len(value) == 10 and value.endswith("X"))
        if value and (len(value) not in (10, 13) or not value[:-1].isdigit() or not valid_last):
            raise serializers.ValidationError(_("ISBN must have 10 or 13 digits."))
        return value

    def validate_cover_url(self, value):
        """Only covers picked from Open Library (GET /api/covers/search/) — never an arbitrary link."""
        if value and not value.startswith(COVER_HOST):
            raise serializers.ValidationError(_("Pick a cover from the Open Library results."))
        return value

    def validate(self, attrs):
        creating = self.instance is None
        library = attrs.get("library", getattr(self.instance, "library", None))
        if library == Listing.Library.SELL:
            # A book for sale needs a condition and a price; a wishlist book doesn't (and gets no Open Library cover).
            condition = attrs.get("condition", getattr(self.instance, "condition", ""))
            price = attrs["price"] if "price" in attrs else getattr(self.instance, "price", None)
            missing = {}
            if not condition:
                missing["condition"] = _("Choose the condition of your copy.")
            if price is None:
                missing["price"] = _("Enter a price.")
            if missing:
                raise serializers.ValidationError(missing)
            if attrs.get("cover_url"):
                raise serializers.ValidationError({"cover_url": _("Books for sale use your own photos.")})
        is_bundle = attrs.get("is_bundle", getattr(self.instance, "is_bundle", False))

        if not creating:
            if self.instance.status == Listing.Status.HIDDEN:
                raise serializers.ValidationError(_("A moderator removed this listing. You can only delete it."))
            if self.instance.status != Listing.Status.ACTIVE:
                raise serializers.ValidationError(_("This listing is closed (sold/bought). Reopen it before editing."))
            # Moving a listing between libraries or bundle/single after creation is not allowed.
            for field in ("library", "is_bundle"):
                if field in attrs and attrs[field] != getattr(self.instance, field):
                    raise serializers.ValidationError(
                        {field: _("This cannot be changed after the listing is created.")}
                    )
            if "uploaded_photos" in attrs:
                raise serializers.ValidationError(
                    {"uploaded_photos": "Use /api/listings/<id>/photos/ to add or remove photos."}
                )

        if creating:
            photos = attrs.get("uploaded_photos", [])
            if attrs.get("library") == Listing.Library.BUY:
                if len(photos) > MAX_PHOTOS:  # wishlist: photos optional, the cover comes from Open Library
                    raise serializers.ValidationError(
                        {"uploaded_photos": _("Upload at most {max} photos.").format(max=MAX_PHOTOS)}
                    )
            elif not (MIN_PHOTOS <= len(photos) <= MAX_PHOTOS):
                raise serializers.ValidationError(
                    {
                        "uploaded_photos": _("Upload between {min} and {max} photos.").format(
                            min=MIN_PHOTOS, max=MAX_PHOTOS
                        )
                    }
                )

        items = attrs.get("bundle_items")
        if is_bundle:
            if (creating or items is not None) and (items is None or len(items) < 2):
                raise serializers.ValidationError({"bundle_items": _("A bundle needs at least 2 books.")})
        elif items:
            raise serializers.ValidationError({"bundle_items": _("Only bundles can contain books.")})
        self._validate_languages(attrs, library)
        return attrs

    def _validate_languages(self, attrs, library):
        translations = attrs.get("translations")
        if translations and library == Listing.Library.SELL:
            raise serializers.ValidationError({"translations": _("Only wishlist books can have several languages.")})
        if translations is None:
            saved = self.instance.translations.all() if self.instance else []
            languages = [t.language for t in saved]
        else:
            languages = [t["language"] for t in translations]
        languages.append(attrs.get("language", getattr(self.instance, "language", None)))
        if len(languages) != len(set(languages)):
            raise serializers.ValidationError({"translations": _("Choose each language once.")})

    # ------------------------------------------------------------------ save

    @transaction.atomic
    def create(self, validated_data):
        photos = validated_data.pop("uploaded_photos", [])
        items = validated_data.pop("bundle_items", None) or []
        translations = validated_data.pop("translations", None) or []
        genres = validated_data.pop("genres")
        listing = Listing.objects.create(**validated_data)
        listing.genres.set(genres)
        for i, image in enumerate(photos):
            ListingPhoto.objects.create(listing=listing, image=image, position=i)
        for i, item in enumerate(items):
            BundleItem.objects.create(listing=listing, position=i, **item)
        for translation in translations:
            WishTranslation.objects.create(listing=listing, **translation)
        return listing

    @transaction.atomic
    def update(self, instance, validated_data):
        items = validated_data.pop("bundle_items", None)
        translations = validated_data.pop("translations", None)
        genres = validated_data.pop("genres", None)
        instance = super().update(instance, validated_data)
        if genres is not None:
            instance.genres.set(genres)
        if items is not None:
            instance.bundle_items.all().delete()
            for i, item in enumerate(items):
                BundleItem.objects.create(listing=instance, position=i, **item)
            instance.save(update_fields=["search_text"])  # books removed from the bundle are no longer found
        if translations is not None:
            instance.translations.all().delete()
            for translation in translations:
                WishTranslation.objects.create(listing=instance, **translation)
        # forget what was prefetched before the edit: the alerts are worked out from the new books and languages
        instance._prefetched_objects_cache = {}
        return instance


class MarketListingSerializer(serializers.ModelSerializer):
    """Compact card for the Market grid: cover photo + bundle contents. Full details: /api/listings/<id>/."""

    owner = serializers.SerializerMethodField()
    genre_names = serializers.SlugRelatedField(source="genres", slug_field="name", many=True, read_only=True)
    cover_photo = serializers.SerializerMethodField()
    bundle_items = BundleItemSerializer(many=True, read_only=True)
    book_count = serializers.SerializerMethodField()

    class Meta:
        model = Listing
        fields = (
            "id",
            "owner",
            "is_bundle",
            "title",
            "author",
            "condition",
            "language",
            "genre_names",
            "price",
            "cover_photo",
            "bundle_items",
            "book_count",
            "created_at",
        )

    def get_owner(self, obj):
        return owner_summary(obj)

    def get_cover_photo(self, obj):
        return obj.cover_image(self.context.get("request"))

    def get_book_count(self, obj):
        return len(obj.bundle_items.all()) if obj.is_bundle else 1


class CloseListingSerializer(serializers.Serializer):
    """A deal for money needs its price. A traded book has none: it counts as 0."""

    final_price = serializers.DecimalField(max_digits=8, decimal_places=2, min_value=0, required=False)
    traded = serializers.BooleanField(default=False)

    def validate(self, attrs):
        if attrs["traded"]:
            attrs["final_price"] = Decimal("0")
        elif "final_price" not in attrs:
            raise serializers.ValidationError({"final_price": self.fields["final_price"].error_messages["required"]})
        return attrs


class GenreCountSerializer(serializers.Serializer):
    genre = serializers.CharField()
    books = serializers.IntegerField()


class StatsSerializer(serializers.Serializer):
    money_earned = serializers.DecimalField(max_digits=12, decimal_places=2)
    money_spent = serializers.DecimalField(max_digits=12, decimal_places=2)
    books_sold = serializers.IntegerField()
    books_bought = serializers.IntegerField()
    top_genre = serializers.CharField(allow_null=True)
    active_selling = serializers.IntegerField()
    active_wishlist = serializers.IntegerField()
    drafts = serializers.IntegerField()  # only the owner gets these numbers
    removed = serializers.IntegerField()  # by a moderator


class PhotoUploadSerializer(serializers.Serializer):
    image = PhotoField()


class AlertIdsSerializer(serializers.Serializer):
    """The body of POST /api/alerts/read/: some alerts, or all of mine without ids."""

    ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1, max_value=2**63 - 1), required=False, allow_null=True, default=None
    )


class InsightsSerializer(StatsSerializer):
    genres_bought = GenreCountSerializer(many=True)


class WishlistAlertSerializer(serializers.ModelSerializer):
    """A book from my wishlist that is for sale: the wish (id, title) + the Market card of the book for sale."""

    wish = serializers.SerializerMethodField()
    listing = MarketListingSerializer(read_only=True)
    seen = serializers.SerializerMethodField()

    class Meta:
        model = WishlistAlert
        fields = ("id", "wish", "listing", "in_bundle", "matched_title", "seen", "created_at")

    def get_wish(self, obj):
        return {"id": obj.wish_id, "title": obj.wish.title}

    def get_seen(self, obj):
        return obj.seen_at is not None
