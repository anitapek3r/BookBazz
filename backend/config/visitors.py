"""Who is asking? Limits for visitors who aren't logged in go by their internet address."""

import ipaddress

from django.conf import settings
from rest_framework.throttling import AnonRateThrottle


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
