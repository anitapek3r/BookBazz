import urllib.error

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from rest_framework.test import APIClient

from books import isbn as isbn_module
from books.isbn import InvalidIsbn, normalize_isbn

User = get_user_model()

HOBBIT_13 = "9780261102217"
HOBBIT_RESPONSE = {
    f"ISBN:{HOBBIT_13}": {
        "title": "The Hobbit",
        "subtitle": "or There and Back Again",
        "authors": [{"url": "https://openlibrary.org/authors/OL26320A", "name": "J.R.R. Tolkien"}],
        "subjects": [
            {"name": "Fantasy fiction"},
            {"name": "Middle Earth (Imaginary place)"},
            {"name": "Classic Literature"},
        ],
        "cover": {"small": "s.jpg", "medium": "m.jpg", "large": "l.jpg"},
        "publish_date": "1995",
        "number_of_pages": 285,
    }
}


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
def fake_open_library(monkeypatch):
    """Replace the real HTTP call; record which ISBNs were requested."""
    calls = []

    def fake_fetch(isbn):
        calls.append(isbn)
        return HOBBIT_RESPONSE if f"ISBN:{isbn}" in HOBBIT_RESPONSE else {}

    monkeypatch.setattr(isbn_module, "_fetch", fake_fetch)
    monkeypatch.setattr(isbn_module, "_fetch_google", lambda isbn: {})  # Google Books knows nothing here
    return calls


# ---------------------------------------------------------------- ISBN validation


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("9780261102217", "9780261102217"),
        ("978-0-261-10221-7", "9780261102217"),
        (" 978 0261 102217 ", "9780261102217"),
        ("0261102214", "0261102214"),  # ISBN-10
        ("080442957X", "080442957X"),  # ISBN-10 with X check digit
        ("080442957x", "080442957X"),
    ],
)
def test_normalize_valid(raw, expected):
    assert normalize_isbn(raw) == expected


@pytest.mark.parametrize("raw", ["9780261102218", "12345", "abcdefghij", "", "0261102215"])
def test_normalize_invalid(raw):
    with pytest.raises(InvalidIsbn):
        normalize_isbn(raw)


# ---------------------------------------------------------------- endpoint


def test_lookup_found(api, fake_open_library):
    res = api.get("/api/isbn/978-0-261-10221-7/")
    assert res.status_code == 200
    assert res.data["title"] == "The Hobbit: or There and Back Again"
    assert res.data["author"] == "J.R.R. Tolkien"
    assert set(res.data["genre_names"]) == {"Fantasy", "Classics"}
    assert len(res.data["genre_ids"]) == 2
    assert res.data["cover_url"] == "l.jpg"
    assert res.data["number_of_pages"] == 285


def test_lookup_is_cached(api, fake_open_library):
    api.get(f"/api/isbn/{HOBBIT_13}/")
    api.get(f"/api/isbn/{HOBBIT_13}/")
    assert fake_open_library == [HOBBIT_13]  # Open Library called only once


def test_lookup_not_found(api, fake_open_library):
    res = api.get("/api/isbn/9780306406157/")
    assert res.status_code == 404


def test_lookup_invalid_isbn(api, fake_open_library):
    res = api.get("/api/isbn/12345/")
    assert res.status_code == 400
    assert fake_open_library == []  # never calls Open Library with garbage


def test_lookup_open_library_down(api, monkeypatch):
    def broken(*args, **kwargs):
        raise urllib.error.URLError("connection refused")

    monkeypatch.setattr(isbn_module.urllib.request, "urlopen", broken)
    res = api.get(f"/api/isbn/{HOBBIT_13}/")
    assert res.status_code == 503


def test_lookup_requires_login(db):
    assert APIClient().get(f"/api/isbn/{HOBBIT_13}/").status_code == 401


# ---------------------------------------------------------------- genre matching


@pytest.mark.django_db
def test_science_fiction_is_not_also_science():
    names = {g.name for g in isbn_module.match_genres(["Science fiction", "Space travel"])}
    assert names == {"Science Fiction"}


@pytest.mark.django_db
def test_no_subjects_no_genres():
    assert isbn_module.match_genres([]) == []


@pytest.mark.django_db
def test_suggests_at_most_three_genres_most_mentioned_first():
    subjects = [
        "Fantasy fiction",
        "Fantasy",
        "Wizards",
        "Dragons",  # Fantasy x4
        "Adventure stories",
        "Adventure and adventurers",  # Adventure x2
        "Juvenile fiction",
        "Children's stories",  # Children's x2
        "History of England",
        "Classic literature",
        "Humor",  # 1 each
    ]
    names = [g.name for g in isbn_module.match_genres(subjects)]
    assert names == ["Fantasy", "Adventure", "Children's"]
