"""
Guessing passwords: after too many wrong ones, logging in has to wait. Counted per account and address, so a stranger can't
lock the owner out, and per address, so nobody tries one password on many accounts. The admin's login is included.
"""

import hashlib

from django.contrib.auth.backends import ModelBackend
from django.core.cache import cache
from django.core.exceptions import PermissionDenied

from config.visitors import client_ip

WAIT_SECONDS = 15 * 60
MAX_WRONG = 10  # one account from one address
MAX_WRONG_PER_ADDRESS = 50  # any accounts: a school or a family can share an address


def _keys(request, email) -> dict[str, int]:
    address = client_ip(request)
    account = hashlib.sha256(f"{address}|{str(email).strip().lower()}".encode()).hexdigest()
    return {f"wrong-login:{account}": MAX_WRONG, f"wrong-login:{address}": MAX_WRONG_PER_ADDRESS}


def must_wait(request, email) -> bool:
    return any(cache.get(key, 0) >= most for key, most in _keys(request, email).items())


def _count_wrong(request, email) -> None:
    for key in _keys(request, email):
        if not cache.add(key, 1, WAIT_SECONDS):
            try:
                cache.incr(key)
            except ValueError:  # it ran out this very moment
                cache.set(key, 1, WAIT_SECONDS)


class LimitedLoginBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        email = username or kwargs.get("email") or ""
        if request is not None and must_wait(request, email):
            raise PermissionDenied  # even the right password: otherwise guessing could go on
        user = super().authenticate(request, username=username, password=password, **kwargs)
        if request is not None:
            if user is None:
                _count_wrong(request, email)
            else:
                cache.delete(next(iter(_keys(request, email))))
        return user
