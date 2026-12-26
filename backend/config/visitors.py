"""Who is asking? Limits for visitors who aren't logged in go by their internet address."""

import ipaddress

from django.conf import settings
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle


def client_ip(request) -> str:
    """
    X-Forwarded-For can't be trusted: a visitor may send their own, and Render only adds to it. On Render every request
    comes through Cloudflare, which writes CF-Connecting-IP itself and refuses a request that already has one.
    """
    address = settings.BEHIND_CLOUDFLARE and request.META.get("HTTP_CF_CONNECTING_IP")
    address = address or request.META.get("REMOTE_ADDR") or "unknown"
    if ":" in address:  # IPv6: every home gets a whole block of addresses, so the block is the visitor
        try:
            return str(ipaddress.ip_network(f"{address}/64", strict=False))
        except ValueError:
            pass
    return address


class VisitorThrottle(AnonRateThrottle):
    def get_ident(self, request):
        return client_ip(request)


class ReaderThrottle(UserRateThrottle):
    """Per reader. The demo account is shared by all visitors, so there each address counts as a reader."""

    def get_cache_key(self, request, view):
        from users.passwords import is_demo  # the login itself uses this file

        ident = f"demo-{client_ip(request)}" if is_demo(request.user) else request.user.pk
        return self.cache_format % {"scope": self.scope, "ident": ident}
