"""books/covers.py — Open Library cover lookup for wishlist books (HTTP faked)."""

from books import covers, isbn

REAL_SEARCH = covers._search_cover_id  # captured before conftest.py stubs it for every test


def use_fake_http(monkeypatch, get_json):
    monkeypatch.setattr(covers, "_search_cover_id", REAL_SEARCH)
    monkeypatch.setattr(covers, "_get_json", get_json)


def test_isbn_first_then_title_and_cached(monkeypatch):
    calls = []

    def get_json(url):
        calls.append(url)
        return {"docs": [{"cover_i": 42}]} if "title=Dune" in url else {"docs": []}

    use_fake_http(monkeypatch, get_json)
    url = covers.find_cover_url("9780441172719", "Dune", "Frank Herbert")
    assert url == "https://covers.openlibrary.org/b/id/42-L.jpg"
    assert "isbn=9780441172719" in calls[0] and "fields=cover_i" in calls[0] and "title=Dune" in calls[1]
    assert covers.find_cover_url("9780441172719", "Dune", "Frank Herbert") == url
    assert len(calls) == 2  # second time from the cache


def test_no_cover_found(monkeypatch):
    use_fake_http(monkeypatch, lambda url: {"docs": [{}]})
    assert covers.find_cover_url("", "Unknown book", "") == ""


def test_open_library_down_is_not_cached(monkeypatch):
    def down(url):
        raise isbn.LookupUnavailable("down")

    use_fake_http(monkeypatch, down)
    assert covers.find_cover_url("", "Dune", "") == ""
    use_fake_http(monkeypatch, lambda url: {"docs": [{"cover_i": 7}]})
    assert covers.find_cover_url("", "Dune", "").endswith("/7-L.jpg")  # tried again, not stuck on ""


# ------------------------------------------------------------------ choosing a cover: GET /api/covers/search/

import pytest  # noqa: E402
from django.contrib.auth import get_user_model  # noqa: E402
from rest_framework.test import APIClient  # noqa: E402

SEARCH = "/api/covers/search/"


@pytest.fixture
def api(db):
    user = get_user_model().objects.create_user(email="d@example.com", password="x-Strong-pass-1", display_name="D")
    client = APIClient()
    client.force_authenticate(user)
    return client


def test_search_lists_covers_to_choose(api, monkeypatch):
    seen = []

    def get_json(url):
        seen.append(url)
        return {
            "docs": [
                {"cover_i": 1, "title": "Dune", "author_name": ["Frank Herbert"], "first_publish_year": 1965},
                {"title": "Dune (no cover)"},
                {"cover_i": 1, "title": "Dune duplicate"},
                {"cover_i": 2, "title": "Dune Messiah", "author_name": ["Frank Herbert", "B", "C"]},
            ]
        }

    monkeypatch.setattr(covers, "_get_json", get_json)
    res = api.get(SEARCH, {"title": "dune", "author": "herbert"})
    assert res.status_code == 200
    assert res.data["results"] == [
        {
            "cover_url": "https://covers.openlibrary.org/b/id/1-L.jpg",
            "thumb_url": "https://covers.openlibrary.org/b/id/1-M.jpg",
            "title": "Dune",
            "author": "Frank Herbert",
            "year": 1965,
        },
        {
            "cover_url": "https://covers.openlibrary.org/b/id/2-L.jpg",
            "thumb_url": "https://covers.openlibrary.org/b/id/2-M.jpg",
            "title": "Dune Messiah",
            "author": "Frank Herbert, B",
            "year": None,
        },
    ]
    assert "title=dune" in seen[0] and "author=herbert" in seen[0]


def test_search_needs_a_title(api):
    assert api.get(SEARCH, {"title": "d"}).status_code == 400


def test_search_open_library_down(api, monkeypatch):
    def down(url):
        raise isbn.LookupUnavailable("down")

    monkeypatch.setattr(covers, "_get_json", down)
    assert api.get(SEARCH, {"title": "dune"}).status_code == 503


def test_fast_url_goes_through_cloudinary_only_on_the_live_site(settings):
    url = "https://covers.openlibrary.org/b/isbn/9780316556347-L.jpg?default=false"
    settings.CLOUDINARY_URL = ""
    assert covers.fast_url(url) == url  # local: Open Library as it is
    settings.CLOUDINARY_URL = "cloudinary://key:secret@mycloud"
    assert covers.fast_url(url) == (
        "https://res.cloudinary.com/mycloud/image/fetch/f_auto,q_auto,w_800,c_limit/"
        "https://covers.openlibrary.org/b/isbn/9780316556347-L.jpg%3Fdefault%3Dfalse"
    )
    assert covers.fast_url("https://example.com/x.jpg") == "https://example.com/x.jpg"  # only Open Library covers
    assert covers.fast_url("") == ""
