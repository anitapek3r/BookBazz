"""Shared test setup for every app."""

import pytest
from django.core.cache import cache


@pytest.fixture(autouse=True)
def fresh_cache():
    """Each test starts with an empty cache (ISBN/cover/city lookups and throttles are cached)."""
    cache.clear()
    yield
    cache.clear()


@pytest.fixture(autouse=True)
def quick_passwords(settings):
    """Real password hashing is slow on purpose, and most of the tests' time went there."""
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]


@pytest.fixture(autouse=True)
def emails_in_the_outbox(settings):
    """Emails are sent in the same thread, into django.core.mail.outbox (pytest-django makes it)."""
    settings.EMAIL_AVAILABLE = True
    settings.EMAIL_IN_BACKGROUND = False


@pytest.fixture(autouse=True)
def no_real_cover_lookups(monkeypatch):
    """No test may call the real Open Library: wishlist covers are looked up when a BUY listing is saved."""
    from books import covers

    monkeypatch.setattr(covers, "_search_cover_id", lambda params: None)


@pytest.fixture(autouse=True)
def no_real_ai(settings):
    """The keys in backend/.env are never used by tests (a test that needs the AI sets a fake key)."""
    settings.OPENROUTER_API_KEY = ""
    settings.GEMINI_API_KEY = ""
