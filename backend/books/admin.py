from django.contrib import admin

from .models import BundleItem, Genre, Listing, ListingPhoto


class ListingPhotoInline(admin.TabularInline):
    model = ListingPhoto
    extra = 0


class BundleItemInline(admin.TabularInline):
    model = BundleItem
    extra = 0


@admin.register(Listing)
class ListingAdmin(admin.ModelAdmin):
    list_display = ("title", "author", "owner", "library", "is_bundle", "price", "status", "created_at")
    list_filter = ("library", "status", "is_bundle", "language", "condition", "genres")
    search_fields = ("title", "author", "owner__email", "bundle_items__title")
    inlines = [ListingPhotoInline, BundleItemInline]
    filter_horizontal = ("genres",)


@admin.register(Genre)
class GenreAdmin(admin.ModelAdmin):
    search_fields = ("name",)
