"""
Where the refresh token (the 14-day key to an account) lives in the browser.

With REFRESH_COOKIE on (the real site) the website never sees it: it travels in an HTTP-only cookie, so even a
script injected into a page can't copy it. Only the 15-minute access token is readable by the page.
The cookie goes to /api/auth/ only, never along with a request another site starts (SameSite=Strict), and every
request that uses it must come from our own website (the Origin header, which a page can't fake).

It is off on the demo: there the site and the API are separate sites (two *.onrender.com names), and browsers
block cookies between sites. The real site needs both under one domain (bookbazz.com + api.bookbazz.com).
"""

from django.conf import settings
from django.utils.translation import gettext as _
from rest_framework.exceptions import PermissionDenied
from rest_framework_simplejwt.settings import api_settings as jwt_settings

from config.websocket import origin_allowed

COOKIE = "bookbazz_refresh"
PATH = "/api/auth/"


def from_our_site(request) -> bool:
    return origin_allowed(request.headers.get("Origin"))


def refresh_token_of(request) -> str:
    """The token in the body (demo, other programs), else the cookie."""
    token = request.data.get("refresh")
    if token:
        return str(token)
    token = request.COOKIES.get(COOKIE, "") if settings.REFRESH_COOKIE else ""
    if token and not from_our_site(request):
        raise PermissionDenied(_("This request didn't come from the BookBazz website."))
    return token


def drop_cookie(response) -> None:
    response.delete_cookie(COOKIE, path=PATH, samesite="Strict")


class RefreshCookieMixin:
    """For views that answer with a "refresh" token: moves it into the cookie when our website is asking."""

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        data = response.data
        if settings.REFRESH_COOKIE and isinstance(data, dict) and "refresh" in data and response.status_code < 300:
            if from_our_site(request):
                response.set_cookie(
                    COOKIE,
                    data.pop("refresh"),
                    max_age=jwt_settings.REFRESH_TOKEN_LIFETIME,
                    path=PATH,
                    httponly=True,
                    samesite="Strict",
                    secure=not settings.DEBUG,
                )
                data["refresh_cookie"] = True
            response["Cache-Control"] = "no-store"
        return response
