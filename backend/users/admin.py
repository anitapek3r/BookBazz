from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from safety.services import suspend_account

from . import accounts
from .models import PickupCity, User


class PickupCityInline(admin.TabularInline):
    model = PickupCity
    extra = 0


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    inlines = [PickupCityInline]
    ordering = ("email",)
    list_display = ("email", "display_name", "is_active", "email_confirmed_at", "is_staff", "date_joined")
    list_filter = ("is_active", "is_staff")
    actions = ("suspend_accounts",)
    search_fields = ("email", "display_name")
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Profile", {"fields": ("display_name", "gender", "language", "email_confirmed_at")}),
        ("Terms of use", {"fields": ("terms_version", "terms_accepted_at")}),
        ("Permissions", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Dates", {"fields": ("last_login", "date_joined")}),
    )
    readonly_fields = ("terms_version", "terms_accepted_at")  # their agreement, not ours to edit
    add_fieldsets = ((None, {"classes": ("wide",), "fields": ("email", "display_name", "password1", "password2")}),)

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if change and "is_active" in form.changed_data:
            accounts.end_sessions(obj)

    @admin.action(description="Suspend the selected accounts", permissions=["change"])
    def suspend_accounts(self, request, queryset):
        for user in queryset.filter(is_staff=False):
            suspend_account(user)

    def user_change_password(self, request, id, form_url=""):
        response = super().user_change_password(request, id, form_url)
        if request.method == "POST" and response.status_code == 302:  # saved: old sessions must not survive it
            accounts.end_sessions(User.objects.get(pk=id))
        return response
