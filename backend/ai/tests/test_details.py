"""ISBN -> "Details" text (GET /api/isbn/<isbn>/details/) and the Google Books backup for ISBN lookups."""

import json
import urllib.error
from unittest import mock

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from rest_framework.test import APIClient

from ai import details
from books import isbn as isbn_module

User = get_user_model()
HOBBIT = "9780261102217"
OL_HOBBIT = {f"ISBN:{HOBBIT}": {"title": "The Hobbit", "authors": [{"name": "J.R.R. Tolkien"}], "subjects": []}}
BLURB = (
    "<p>Bilbo Baggins is a hobbit who enjoys a comfortable life.</p> His life changes when the wizard Gandalf "
    "arrives with thirteen dwarves. They set out to win back a treasure guarded by the dragon Smaug. "
    "It is a classic adventure loved by readers of every age, and the start of a world that grew into a legend."
)


@pytest.fixture(autouse=True)
def clear_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def api(db):
    user = User.objects.create_user(email="dana@example.com", password="x-Strong-pass-1", display_name="Dana")
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture
def books_apis(monkeypatch):
    """Open Library knows the Hobbit; Google Books has its description."""
    monkeypatch.setattr(isbn_module, "_fetch", lambda isbn: OL_HOBBIT if isbn == HOBBIT else {})
    monkeypatch.setattr(isbn_module, "_fetch_google", lambda isbn: {"title": "The Hobbit", "description": BLURB})


def gemini_reply(text):
    body = json.dumps({"candidates": [{"content": {"role": "model", "parts": [{"text": text}]}}]}).encode()
    return mock.MagicMock(__enter__=lambda s: mock.MagicMock(read=lambda: body), __exit__=lambda *a: False)


def test_without_ai_uses_the_description(api, books_apis, settings):
    settings.GEMINI_API_KEY = ""
    res = api.get(f"/api/isbn/{HOBBIT}/details/")
    assert res.status_code == 200
    assert res.data["source"] == "description"
    assert res.data["details"].startswith("Bilbo Baggins is a hobbit")
    assert "<p>" not in res.data["details"]
    assert len(res.data["details"]) <= details.MAX_FALLBACK_CHARS


def test_with_ai_gemini_writes_it(api, books_apis, settings):
    settings.GEMINI_API_KEY = "test-key"
    with mock.patch(
        "ai.gemini.urllib.request.urlopen", return_value=gemini_reply("A hobbit goes on an adventure.")
    ) as m:
        res = api.get(f"/api/isbn/{HOBBIT}/details/")
    assert res.data == {"details": "A hobbit goes on an adventure.", "source": "gemini"}
    prompt = json.loads(m.call_args.args[0].data)["contents"][0]["parts"][0]["text"]
    assert "The Hobbit" in prompt and "Smaug" in prompt and "<p>" not in prompt


def test_ai_quota_used_up_falls_back(api, books_apis, settings):
    settings.GEMINI_API_KEY = "test-key"
    quota = urllib.error.HTTPError("u", 429, "Too Many Requests", {}, None)
    with mock.patch("ai.gemini.urllib.request.urlopen", side_effect=quota):
        res = api.get(f"/api/isbn/{HOBBIT}/details/")
    assert res.data["source"] == "description"


def test_no_description_anywhere(api, monkeypatch):
    monkeypatch.setattr(isbn_module, "_fetch", lambda isbn: OL_HOBBIT)
    monkeypatch.setattr(isbn_module, "_fetch_google", lambda isbn: {})
    monkeypatch.setattr(isbn_module, "_open_library_description", lambda isbn: "")
    assert api.get(f"/api/isbn/{HOBBIT}/details/").data == {"details": "", "source": "none"}


def test_details_bad_isbn(api):
    assert api.get("/api/isbn/123/details/").status_code == 400


def test_open_library_description_from_the_work(monkeypatch):
    pages = {
        f"{isbn_module.OPEN_LIBRARY_BASE}/isbn/{HOBBIT}.json": {"works": [{"key": "/works/OL1W"}]},
        f"{isbn_module.OPEN_LIBRARY_BASE}/works/OL1W.json": {"description": {"value": "A work description."}},
    }
    monkeypatch.setattr(isbn_module, "_get_json", lambda url: pages.get(url, {}))
    assert isbn_module._open_library_description(HOBBIT) == "A work description."


def test_shorten_keeps_whole_sentences():
    text = "One. " * 200
    out = details.shorten(text.strip(), 50)
    assert out.endswith(".") and len(out) <= 50


# ------------------------------------------------------------------ Google Books backup for the lookup


def test_lookup_falls_back_to_google_books(api, monkeypatch):
    monkeypatch.setattr(isbn_module, "_fetch", lambda isbn: {})  # Open Library doesn't know it
    monkeypatch.setattr(
        isbn_module,
        "_fetch_google",
        lambda isbn: {
            "title": "הנסיך הקטן",
            "authors": ["אנטואן דה סנט-אכזופרי"],
            "categories": ["Juvenile Fiction / Classics"],
            "imageLinks": {"thumbnail": "http://books.google.com/x.jpg"},
            "publishedDate": "2001",
            "pageCount": 96,
        },
    )
    res = api.get(f"/api/isbn/{HOBBIT}/")
    assert res.status_code == 200
    assert res.data["source"] == "google_books"
    assert res.data["title"] == "הנסיך הקטן"
    assert set(res.data["genre_names"]) == {"Children's", "Classics"}
    assert res.data["cover_url"] == "https://books.google.com/x.jpg"


def test_lookup_open_library_down_google_works(api, monkeypatch):
    def down(isbn):
        raise isbn_module.LookupUnavailable("down")

    monkeypatch.setattr(isbn_module, "_fetch", down)
    monkeypatch.setattr(isbn_module, "_fetch_google", lambda isbn: {"title": "Backup title"})
    assert api.get(f"/api/isbn/{HOBBIT}/").data["title"] == "Backup title"


def test_google_books_request(monkeypatch, settings):
    settings.GOOGLE_BOOKS_API_KEY = ""
    seen = []
    monkeypatch.setattr(
        isbn_module, "_get_json", lambda url: seen.append(url) or {"items": [{"volumeInfo": {"title": "T"}}]}
    )
    assert isbn_module._fetch_google(HOBBIT) == {"title": "T"}
    assert seen[0].startswith(isbn_module.GOOGLE_BOOKS_URL) and f"isbn%3A{HOBBIT}" in seen[0] and "key=" not in seen[0]
