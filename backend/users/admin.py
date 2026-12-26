from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.html import format_html

from safety.services import close_live_connections, suspend_account

from . import pictures
from .models import PickupCity, User


class PickupCityInline(admin.TabularInline):
    model = PickupCity
    extra = 0


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    inlines = [PickupCityInline]
    ordering = ("email",)
    list_display = ("email", "display_name", "is_active", "is_staff", "date_joined")
    list_filter = ("is_active", "is_staff")
    actions = ("remove_pictures", "suspend_accounts")
    readonly_fields = ("picture_preview",)
    search_fields = ("email", "display_name")
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Profile", {"fields": ("display_name", "picture_preview", "first_name", "last_name")}),
        ("Permissions", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Dates", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = ((None, {"classes": ("wide",), "fields": ("email", "display_name", "password1", "password2")}),)

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if change and not obj.is_active and "is_active" in form.changed_data:
            close_live_connections(obj.pk)

    @admin.display(description="Profile picture")
    def picture_preview(self, obj):
        return format_html('<img src="{}" width="160" alt="">', obj.picture.url) if obj.picture else "-"

    @admin.action(description="Remove the profile pictures of the selected accounts", permissions=["change"])
    def remove_pictures(self, request, queryset):
        for user in queryset:
            pictures.remove_picture(user, by_moderator=True)

    @admin.action(description="Suspend the selected accounts", permissions=["change"])
    def suspend_accounts(self, request, queryset):
        for user in queryset.filter(is_staff=False):
            suspend_account(user)
