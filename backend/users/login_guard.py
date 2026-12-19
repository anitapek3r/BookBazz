"""
Stops password guessing. Every try is counted before the password is checked, in three counters that empty after
15 minutes: this address on this account (a person mistyping), the account from anywhere (guessing from many
addresses), and the address on any account (one machine trying many accounts). Unknown emails are counted the same
way, so the answer never tells whether an account exists.
"""

from django.core.cache import cache
from django.utils.translation import ngettext
from rest_framework.exceptions import Throttled

from config.throttling import client_ip, short_hash

WINDOW = 15 * 60
PER_ADDRESS_AND_ACCOUNT = 5
PER_ACCOUNT = 25
PER_ADDRESS = 50


class TooManyTries(Throttled):
    def __init__(self):
        minutes = WINDOW // 60
        super().__init__()
        self.detail = ngettext(
            "Too many wrong passwords. Try again in {n} minute, or reset your password.",
            "Too many wrong passwords. Try again in {n} minutes, or reset your password.",
            minutes,
        ).format(n=minutes)


def _keys(request, email):
    email, ip = email.strip().lower(), client_ip(request)
    return {
        "login:pair:" + short_hash(email, ip): PER_ADDRESS_AND_ACCOUNT,
        "login:account:" + short_hash(email): PER_ACCOUNT,
        "login:address:" + short_hash(ip): PER_ADDRESS,
    }


def _count(key) -> int:
    cache.add(key, 0, WINDOW)
    try:
        return cache.incr(key)
    except ValueError:  # it expired between the two lines
        cache.set(key, 1, WINDOW)
        return 1


def count_try(request, email) -> None:
    """Call before checking a password. Raises TooManyTries (429) over the limit."""
    over = [_count(key) > limit for key, limit in _keys(request, email).items()]
    if any(over):
        raise TooManyTries()


def forget_tries(request, email) -> None:
    """After a correct password or a reset: start counting this account again (the address keeps its count)."""
    cache.delete_many([key for key in _keys(request, email) if "address" not in key])
