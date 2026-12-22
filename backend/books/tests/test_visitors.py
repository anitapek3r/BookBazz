"""Browsing without an account: the Market and books for sale are open, who sells them and everything else isn't."""

import pytest
from rest_framework.test import APIClient

from books import services
from books.models import Listing
from books.tests.test_market import api, dana, make, omer, titles  # noqa: F401  (fixtures)
from config.throttling import VisitorThrottle
from users.models import PickupCity

MARKET = "/api/market/"


@pytest.fixture
def visitor(db):
    return APIClient()


@pytest.fixture
def book(dana):  # noqa: F811
    PickupCity.objects.create(user=dana, name="Haifa", full_name="Haifa, Israel", latitude=32.8, longitude=35)
    return make(dana, "Dune", "Frank Herbert")


def test_a_visitor_can_search_the_market(visitor, dana, book):  # noqa: F811
    make(dana, "Emma")
    make(dana, "On a wishlist", library="BUY")
    services.close_listing(make(dana, "Already sold"), 10)
    assert sorted(titles(visitor.get(MARKET))) == ["Dune", "Emma"]
    assert titles(visitor.get(MARKET, {"search": "herbert"})) == ["Dune"]


def test_a_visitor_sees_the_book_but_not_who_sells_it(visitor, api, dana, book):  # noqa: F811
    for url in (MARKET, f"/api/listings/{book.id}/"):
        res = visitor.get(url)
        assert res.status_code == 200
        listing = res.data["results"][0] if url == MARKET else res.data
        assert listing["title"] == "Dune" and listing["owner"] == {"pickup_cities": ["Haifa"]}
        assert "Dana" not in res.content.decode()
        assert "Dana" in api.get(url).content.decode()  # a reader does see the name


def test_a_visitor_cant_open_wishlists_or_books_that_arent_for_sale(visitor, dana):  # noqa: F811
    sold, removed, wish = make(dana, "Sold"), make(dana, "Removed"), make(dana, "Wish", library="BUY")
    services.close_listing(sold, 10)
    Listing.objects.filter(pk=removed.pk).update(status=Listing.Status.HIDDEN)
    for listing in (sold, removed, wish):
        assert visitor.get(f"/api/listings/{listing.id}/").status_code == 404


def test_books_of_a_suspended_reader_are_gone_for_visitors_too(visitor, dana, book):  # noqa: F811
    dana.is_active = False
    dana.save()
    assert titles(visitor.get(MARKET)) == []
    assert visitor.get(f"/api/listings/{book.id}/").status_code == 404


def test_everything_else_still_needs_a_login(visitor, dana, book):  # noqa: F811
    url = f"/api/listings/{book.id}/"
    assert visitor.get("/api/listings/").status_code == 401
    assert visitor.post("/api/listings/", {"title": "x"}).status_code == 401
    assert visitor.patch(url, {"title": "x"}).status_code == 401
    assert visitor.delete(url).status_code == 401
    assert visitor.post(f"{url}close/", {"final_price": 1}).status_code == 401
    assert visitor.post(f"{url}photos/").status_code == 401
    assert visitor.get(f"/api/users/{dana.id}/").status_code == 401
    assert visitor.post("/api/conversations/", {"listing_id": book.id}).status_code == 401
    book.refresh_from_db()
    assert book.title == "Dune"


def test_visitors_are_slowed_down_and_readers_arent(visitor, api, book, monkeypatch):  # noqa: F811
    monkeypatch.setattr(VisitorThrottle, "rate", "2/min")
    assert visitor.get(MARKET).status_code == 200
    assert visitor.get(f"/api/listings/{book.id}/").status_code == 200  # one limit for both
    assert visitor.get(MARKET).status_code == 429
    assert all(api.get(MARKET).status_code == 200 for _ in range(4))
