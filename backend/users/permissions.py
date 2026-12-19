from django.utils.translation import gettext_lazy as _
from rest_framework.permissions import SAFE_METHODS, BasePermission


class EmailConfirmed(BasePermission):
    """
    Reading and deleting are always open; adding books, chatting and trading need a confirmed email address
    (settings.REQUIRE_CONFIRMED_EMAIL: on for the real site, off for the class demo).
    """

    message = _("Confirm your email address first. We sent you a link when you signed up.")
    code = "email_not_confirmed"

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS or request.method == "DELETE":
            return True
        return not request.user.needs_email_confirmation
