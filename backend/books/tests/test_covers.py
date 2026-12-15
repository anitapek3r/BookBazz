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
