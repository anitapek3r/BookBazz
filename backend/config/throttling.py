"""
Rate limits shared by the apps. Each class has its own `scope`, so one limit never eats into another
(the counter's cache key is made of the scope and the user or address).
"""

import hashlib

from django.conf import settings
from rest_framework.throttling import SimpleRateThrottle


def client_ip(request) -> str:
    """
    The visitor's address. X-Forwarded-For can't be trusted on its own: anyone can send one and look like a new
    visitor on every try. CLIENT_IP_HEADER names a header that the host's own proxy always overwrites
    (on Render: CF-Connecting-IP). Without it, the address of the connection is used.
    """
    header = settings.CLIENT_IP_HEADER
    value = request.META.get("HTTP_" + header.upper().replace("-", "_"), "").strip() if header else ""
    return value or request.META.get("REMOTE_ADDR", "")


def short_hash(*parts) -> str:
    return hashlib.sha256("|".join(str(p) for p in parts).encode()).hexdigest()[:32]


class AddressThrottle(SimpleRateThrottle):
    """Per visitor address (logged in or not)."""

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": short_hash(client_ip(request))}


class PerUserThrottle(SimpleRateThrottle):
    """Per account, whatever address it uses."""

    def get_cache_key(self, request, view):
        if not request.user.is_authenticated:
            return None
        return self.cache_format % {"scope": self.scope, "ident": request.user.pk}


class VisitorThrottle(AddressThrottle):
    """Reading without an account (Market, a book for sale): plenty for a person, too slow to copy the whole site."""

    scope = "visitor"
    rate = "120/min"

    def get_cache_key(self, request, view):
        return None if request.user.is_authenticated else super().get_cache_key(request, view)
