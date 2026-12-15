"""
Which web pages may open the live-chat WebSocket.

The browser sends an Origin header with every WebSocket handshake. Locally the React dev server and Django share
the host name (localhost), but in production the frontend is its own site (e.g. https://bookbazz.onrender.com) and
the API another (https://bookbazz-api.onrender.com) — so "same host as ALLOWED_HOSTS" is not enough. An origin is
allowed when it is one of Django's ALLOWED_HOSTS, or allowed by the CORS settings the REST API already uses
(CORS_ALLOWED_ORIGINS / CORS_ALLOWED_ORIGIN_REGEXES). Login is still required: the JWT in ?token= is checked after this.
"""

import re
from urllib.parse import urlparse

from channels.security.websocket import OriginValidator
from django.conf import settings
from django.http.request import validate_host


def origin_allowed(origin: str | None) -> bool:
    """`origin` like "https://bookbazz.onrender.com" (scheme + host + optional port)."""
    if not origin:
        return False
    origin = origin.rstrip("/")
    hostname = urlparse(origin).hostname
    if not hostname:
        return False
    if validate_host(hostname, settings.ALLOWED_HOSTS):
        return True
    if origin in getattr(settings, "CORS_ALLOWED_ORIGINS", []):
        return True
    return any(re.match(pattern, origin) for pattern in getattr(settings, "CORS_ALLOWED_ORIGIN_REGEXES", []))


class FrontendOriginValidator(OriginValidator):
    def __init__(self, application):
        super().__init__(application, allowed_origins=[])

    def valid_origin(self, parsed_origin):
        if parsed_origin is None or not parsed_origin.scheme or not parsed_origin.netloc:
            return False
        return origin_allowed(f"{parsed_origin.scheme}://{parsed_origin.netloc}")
