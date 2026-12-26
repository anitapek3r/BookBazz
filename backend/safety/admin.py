import json

from django.contrib import admin, messages
from django.urls import reverse
from django.utils.html import format_html

from users.pictures import remove_picture

from . import services
from .models import Block, Report


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    """The moderators' screen: open reports first; choose some, then an action from the list."""

    list_display = (
        "id",
        "status",
        "kind",
        "reason",
        "what",
        "reported_user",
        "reporter",
        "times_reported",
        "created_at",
    )
    list_filter = ("status", "kind", "reason")
    search_fields = ("reported_user__email", "reported_user__display_name", "details")
    list_select_related = ("reported_user", "reporter")
    ordering = ("-status", "-created_at")  # OPEN, DISMISSED, ACTED
    actions = ("hide_listings", "remove_pictures", "suspend_accounts", "dismiss")
    fields = (
        "status",
        "kind",
        "reason",
        "details",
        "evidence",
        "listing_link",
        "reported_user",
        "reporter",
        "created_at",
        "handled_at",
        "handled_by",
    )
    readonly_fields = fields

    def has_add_permission(self, request):
        return False

    @admin.display(description="What was reported")
    def what(self, obj):
        return (obj.snapshot.get("title") or obj.snapshot.get("text") or obj.snapshot.get("user") or "")[:80]

    @admin.display(description="Reports about this user")
    def times_reported(self, obj):
        return Report.objects.filter(reported_user=obj.reported_user).count() if obj.reported_user else "-"

    @admin.display(description="As it was when reported")
    def evidence(self, obj):
        return format_html(
            '<pre style="white-space:pre-wrap">{}</pre>', json.dumps(obj.snapshot, ensure_ascii=False, indent=2)
        )

    @admin.display(description="Listing")
    def listing_link(self, obj):
        if not obj.listing:
            return "-"
        return format_html(
            '<a href="{}">{}</a>', reverse("admin:books_listing_change", args=[obj.listing_id]), obj.listing
        )

    @admin.action(description="Hide the reported listings", permissions=["change"])
    def hide_listings(self, request, queryset):
        done = 0
        for report in queryset.select_related("listing__owner"):
            if report.listing:
                services.hide_listing(report.listing)
                services.close_report(report, request.user, Report.Status.ACTED)
                done += 1
        self.message_user(request, f"{done} listing(s) hidden.", messages.SUCCESS if done else messages.WARNING)

    @admin.action(description="Remove the reported users' profile pictures", permissions=["change"])
    def remove_pictures(self, request, queryset):
        done = 0
        for report in queryset.select_related("reported_user"):
            if report.reported_user and report.reported_user.picture:
                remove_picture(report.reported_user, by_moderator=True)
                services.close_report(report, request.user, Report.Status.ACTED)
                done += 1
        self.message_user(request, f"{done} picture(s) removed.", messages.SUCCESS if done else messages.WARNING)

    @admin.action(description="Suspend the reported accounts", permissions=["change"])
    def suspend_accounts(self, request, queryset):
        done = 0
        for report in queryset.select_related("reported_user"):
            user = report.reported_user
            if user and not user.is_staff:
                services.suspend_account(user)
                services.close_report(report, request.user, Report.Status.ACTED)
                done += 1
        self.message_user(request, f"{done} account(s) suspended.", messages.SUCCESS if done else messages.WARNING)

    @admin.action(description="Dismiss: no problem found", permissions=["change"])
    def dismiss(self, request, queryset):
        for report in queryset:
            services.close_report(report, request.user, Report.Status.DISMISSED)


@admin.register(Block)
class BlockAdmin(admin.ModelAdmin):
    list_display = ("blocker", "blocked", "created_at")
    list_select_related = ("blocker", "blocked")
    raw_id_fields = ("blocker", "blocked")
