"""
Two kinds of keys:

1. Login tokens (JWT). `SessionRefreshToken` writes the user's `session_version` into every token; raising the
   number (accounts.end_sessions) makes every token of that account worthless at once, on every device.
2. Links in emails (confirm the address, new password, change the address): signed by Django, so nobody can make
   one up. They expire, and carry a fingerprint of the account, so a link stops working once it has been used.
"""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core import signing
from django.utils.crypto import constant_time_compare, salted_hmac
from rest_framework_simplejwt.tokens import RefreshToken

VERSION_CLAIM = "sv"

CONFIRM_EMAIL = "confirm-email"
RESET_PASSWORD = "reset-password"
CHANGE_EMAIL = "change-email"
LIFETIME = {
    CONFIRM_EMAIL: timedelta(days=3),
    RESET_PASSWORD: timedelta(hours=1),
    CHANGE_EMAIL: timedelta(days=1),
}


class SessionRefreshToken(RefreshToken):
    @classmethod
    def for_user(cls, user):
        token = super().for_user(user)
        token[VERSION_CLAIM] = user.session_version  # copied into the access token too
        return token


def session_is_current(token, user) -> bool:
    return token.get(VERSION_CLAIM, 0) == user.session_version


def login_tokens(user) -> dict:
    refresh = SessionRefreshToken.for_user(user)
    return {"access": str(refresh.access_token), "refresh": str(refresh)}


def _fingerprint(purpose: str, user) -> str:
    # A new password or address changes it, so older links die. Confirming an address may be repeated safely.
    parts = [user.pk, user.email]
    if purpose != CONFIRM_EMAIL:
        parts += [user.password, user.session_version]
    return salted_hmac(f"bookbazz.{purpose}", "|".join(map(str, parts)), algorithm="sha256").hexdigest()


def make_link_token(purpose: str, user, **extra) -> str:
    return signing.dumps({**extra, "user": user.pk, "fp": _fingerprint(purpose, user)}, salt=f"bookbazz.{purpose}")


def read_link_token(purpose: str, token):
    """(user, data) for a valid link, else None: made up, expired, already used, or the account is gone."""
    try:
        data = signing.loads(str(token), salt=f"bookbazz.{purpose}", max_age=LIFETIME[purpose])
    except signing.BadSignature:  # also expired
        return None
    user = get_user_model().objects.filter(pk=data["user"], is_active=True).first()
    if user is None or not constant_time_compare(data["fp"], _fingerprint(purpose, user)):
        return None
    return user, data
