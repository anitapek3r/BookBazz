from django.conf import settings
from django.db import models
from django.utils import timezone


class Block(models.Model):
    """`blocker` doesn't want to meet `blocked`: neither sees the other's books or can write or trade."""

    blocker = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="blocks_made")
    blocked = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="blocks_received")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["blocker", "blocked"], name="one_block_per_pair"),
            models.CheckConstraint(condition=~models.Q(blocker=models.F("blocked")), name="no_self_block"),
        ]

    def __str__(self):
        return f"{self.blocker_id} blocked {self.blocked_id}"


class Report(models.Model):
    """A reader tells the moderators about a listing, a chat message or a user. Handled in /admin/."""

    class Kind(models.TextChoices):
        LISTING = "LISTING", "Listing"
        MESSAGE = "MESSAGE", "Message"
        USER = "USER", "User"

    class Reason(models.TextChoices):
        SPAM = "SPAM", "Spam"
        SCAM = "SCAM", "Scam"
        OFFENSIVE = "OFFENSIVE", "Offensive"
        OTHER = "OTHER", "Something else"

    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        ACTED = "ACTED", "Action taken"
        DISMISSED = "DISMISSED", "No problem found"

    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="reports_sent"
    )
    reported_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="reports_received"
    )
    kind = models.CharField(max_length=8, choices=Kind.choices)
    listing = models.ForeignKey("books.Listing", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    message = models.ForeignKey("chat.Message", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    reason = models.CharField(max_length=10, choices=Reason.choices)
    details = models.TextField(blank=True, max_length=1000)
    # What it looked like when it was reported: the other side may edit or delete it afterwards.
    snapshot = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN, db_index=True)
    created_at = models.DateTimeField(default=timezone.now)
    handled_at = models.DateTimeField(null=True, blank=True)
    handled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.get_kind_display()} report #{self.pk} ({self.get_reason_display()})"
