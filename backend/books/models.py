from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from .text import search_key, search_text

MIN_PHOTOS = 1  # books for sale; wishlist books need no photo (their cover comes from Open Library)
MAX_PHOTOS = 10
MAX_BUNDLE_BOOKS = 50
MAX_DETAILS = 5000  # letters


class Genre(models.Model):
    name = models.CharField(max_length=50, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class ListingQuerySet(models.QuerySet):
    def visible_to(self, user):
        """Books this user may see: still active, owner not suspended, and no block between the two."""
        from safety.models import Block

        return (
            self.filter(status=Listing.Status.ACTIVE, owner__is_active=True)
            .exclude(owner__in=Block.objects.filter(blocker=user).values("blocked"))
            .exclude(owner__in=Block.objects.filter(blocked=user).values("blocker"))
        )


class Listing(models.Model):
    """One book, or one bundle of books, in a user's Selling or Buying library."""

    class Library(models.TextChoices):
        SELL = "SELL", "Selling library"
        BUY = "BUY", "Buying library (wishlist)"

    class Condition(models.TextChoices):
        NEW = "NEW", "New"
        LIKE_NEW = "LIKE_NEW", "Like new"
        VERY_GOOD = "VERY_GOOD", "Very good"
        GOOD = "GOOD", "Good"
        ACCEPTABLE = "ACCEPTABLE", "Acceptable"

    class Language(models.TextChoices):
        EN = "EN", "English"
        HE = "HE", "Hebrew"
        RU = "RU", "Russian"
        OTHER = "OTHER", "Other"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        SOLD = "SOLD", "Sold"
        BOUGHT = "BOUGHT", "Bought"
        HIDDEN = "HIDDEN", "Removed by a moderator"  # safety/services.hide_listing
        DRAFT = "DRAFT", "Draft"  # private and unfinished: no photo, condition, price or genre yet (books/drafts.py)

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="listings")
    library = models.CharField(max_length=4, choices=Library.choices)
    is_bundle = models.BooleanField(default=False)
    # For a bundle, `title` holds the series name.
    title = models.CharField(max_length=200)
    author = models.CharField(max_length=120)
    condition = models.CharField(max_length=12, choices=Condition.choices, blank=True)  # required for books for sale
    language = models.CharField(max_length=5, choices=Language.choices)
    genres = models.ManyToManyField(Genre, related_name="listings")
    # Required for books for sale; the wishlist form only asks for cover, title, author, genres and language.
    price = models.DecimalField(
        max_digits=8, decimal_places=2, validators=[MinValueValidator(0)], null=True, blank=True
    )
    details = models.TextField(blank=True)
    isbn = models.CharField(max_length=13, blank=True)
    # Wishlist (BUY) books: cover image from the Open Library Covers API (books/covers.py), "" if none found.
    cover_url = models.URLField(max_length=300, blank=True)
    # Search keys of title, author and the books inside a bundle (books/text.py): "|jrrtolkien|thehobbit|".
    # Kept up to date by save() here and in BundleItem; searched by books.text.filter_search.
    search_text = models.TextField(blank=True, editable=False)
    # Search key of the title alone ("thehobbit"): exact-title matching for TRADE and wishlist alerts.
    title_key = models.CharField(max_length=200, blank=True, db_index=True, editable=False)

    status = models.CharField(max_length=6, choices=Status.choices, default=Status.ACTIVE)
    final_price = models.DecimalField(
        max_digits=8, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(0)]
    )
    traded = models.BooleanField(default=False)  # sold / bought for another book, not for money: final_price is 0
    closed_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = ListingQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["library", "status"]),
            models.Index(fields=["owner", "library"]),
        ]

    def __str__(self):
        kind = "Bundle" if self.is_bundle else "Book"
        return f"{kind}: {self.title} ({self.get_library_display()}, {self.owner.display_name})"

    def save(self, *args, **kwargs):
        self.search_text = self.build_search_text()
        self.title_key = search_key(self.title)[:200]
        update_fields = kwargs.get("update_fields")
        if update_fields is not None:
            kwargs["update_fields"] = list({*update_fields, "search_text", "title_key"})
        super().save(*args, **kwargs)

    @property
    def min_photos(self) -> int:
        """A book for sale keeps at least one photo. The wishlist and drafts can have none."""
        for_sale = self.library == self.Library.SELL and self.status != self.Status.DRAFT
        return MIN_PHOTOS if for_sale else 0

    def cover_image(self, request=None):
        """First photo (absolute URL if a request is given), else the Open Library cover, else None."""
        photos = list(self.photos.all())  # use with prefetch_related("photos")
        if photos:
            url = photos[0].image.url
            return request.build_absolute_uri(url) if request else url
        from .covers import fast_url

        return fast_url(self.cover_url) or None

    @property
    def book_count(self):
        """How many books this listing represents (used by the stats)."""
        return self.bundle_items.count() if self.is_bundle else 1

    def build_search_text(self) -> str:
        items = list(self.bundle_items.values_list("title", "author")) if self.pk else []
        return search_text(self.title, self.author, *(text for item in items for text in item))


def listing_photo_path(instance, filename):
    return f"listings/{instance.listing_id}/{filename}"


class ListingPhoto(models.Model):
    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name="photos")
    image = models.ImageField(upload_to=listing_photo_path)
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["position", "id"]

    def __str__(self):
        return f"Photo {self.position} of {self.listing_id}"


class BundleItem(models.Model):
    """A single book inside a bundle listing."""

    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name="bundle_items")
    title = models.CharField(max_length=200)
    author = models.CharField(max_length=120, blank=True)
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["position", "id"]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # the bundle is found by the books inside it
        Listing.objects.filter(pk=self.listing_id).update(search_text=self.listing.build_search_text())


class WishTranslation(models.Model):
    """
    Another language a wishlist (BUY) book is wanted in, with its title and author in that language ("" = the same as
    the listing's own). The listing's `language` / `title` / `author` are the first language. See books/wishes.py.
    """

    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name="translations")
    language = models.CharField(max_length=5, choices=Listing.Language.choices)
    title = models.CharField(max_length=200, blank=True)
    author = models.CharField(max_length=120, blank=True)
    title_key = models.CharField(max_length=200, blank=True, db_index=True, editable=False)

    class Meta:
        ordering = ["id"]
        constraints = [models.UniqueConstraint(fields=["listing", "language"], name="one_translation_per_language")]

    def __str__(self):
        return f"{self.title or self.listing.title} ({self.get_language_display()})"

    def save(self, *args, **kwargs):
        self.title_key = search_key(self.title)[:200]
        super().save(*args, **kwargs)


class WishlistAlert(models.Model):
    """
    "A book from your wishlist is for sale": `listing` (someone else's ACTIVE book or bundle for sale) matches `wish`
    (an ACTIVE book in `user`'s Buying library) by title, author and language, like TRADE does (books/wishes.py). Kept in sync whenever
    either side is added, edited, closed or reopened; deleted with either listing.
    """

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="wishlist_alerts")
    wish = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name="alerts_as_wish")
    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name="alerts_as_listing")
    # the wished book was found inside a bundle (`matched_title` = that book's title in the bundle)
    in_bundle = models.BooleanField(default=False)
    matched_title = models.CharField(max_length=200, blank=True)
    seen_at = models.DateTimeField(null=True, blank=True)
    # deleted by the user (✕ / Clear all): kept, hidden, so re-syncing the same match doesn't bring it back
    dismissed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [models.UniqueConstraint(fields=["wish", "listing"], name="one_alert_per_wish_and_listing")]
        indexes = [models.Index(fields=["user", "seen_at"])]

    def __str__(self):
        return f"{self.user} wants {self.wish.title}: listing {self.listing_id}"
