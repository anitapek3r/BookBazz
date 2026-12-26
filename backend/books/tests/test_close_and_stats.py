from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from books import services
from books.models import BundleItem, Genre, Listing

User = get_user_model()
STATS = "/api/profile/stats/"


@pytest.fixture
def dana(db):
    return User.objects.create_user(email="dana@example.com", password="x-Strong-pass-1", display_name="Dana")


@pytest.fixture
def omer(db):
    return User.objects.create_user(email="omer@example.com", password="x-Strong-pass-1", display_name="Omer")


@pytest.fixture
def api(dana):
    client = APIClient()
    client.force_authenticate(dana)
    return client


def make(owner, library="SELL", title="Book", genres=("Fantasy",), bundle=None, price="50"):
    """Create a listing directly in the DB (photo rules are tested in test_listings.py)."""
    listing = Listing.objects.create(
        owner=owner,
        library=library,
        title=title,
        author="Someone",
        condition="GOOD",
        language="EN",
        price=Decimal(price),
        is_bundle=bool(bundle),
    )
    listing.genres.set(Genre.objects.filter(name__in=genres))
    for i, t in enumerate(bundle or []):
        BundleItem.objects.create(listing=listing, title=t, position=i)
    return listing


def close_url(listing):
    return f"/api/listings/{listing.id}/close/"


# ---------------------------------------------------------------- close / reopen


def test_mark_selling_listing_as_sold(api, dana):
    listing = make(dana, "SELL")
    res = api.post(close_url(listing), {"final_price": "42.50"}, format="json")
    assert res.status_code == 200, res.data
    assert res.data["status"] == "SOLD"
    assert res.data["final_price"] == "42.50"
    assert res.data["closed_at"] is not None


def test_mark_wishlist_listing_as_bought(api, dana):
    listing = make(dana, "BUY")
    res = api.post(close_url(listing), {"final_price": "30"}, format="json")
    assert res.status_code == 200
    assert res.data["status"] == "BOUGHT"


def test_close_requires_valid_final_price(api, dana):
    listing = make(dana)
    assert api.post(close_url(listing), {}, format="json").status_code == 400
    assert api.post(close_url(listing), {"final_price": "-1"}, format="json").status_code == 400


def test_cannot_close_twice(api, dana):
    listing = make(dana)
    api.post(close_url(listing), {"final_price": "10"}, format="json")
    assert api.post(close_url(listing), {"final_price": "10"}, format="json").status_code == 400


def test_only_owner_can_close(dana, omer):
    listing = make(dana)
    other = APIClient()
    other.force_authenticate(omer)
    assert other.post(close_url(listing), {"final_price": "10"}, format="json").status_code == 403
    assert Listing.objects.get(id=listing.id).status == "ACTIVE"


def test_reopen_undoes_sold(api, dana):
    listing = make(dana)
    api.post(close_url(listing), {"final_price": "10"}, format="json")
    res = api.post(f"/api/listings/{listing.id}/reopen/")
    assert res.status_code == 200
    assert res.data["status"] == "ACTIVE"
    assert res.data["final_price"] is None
    assert api.post(f"/api/listings/{listing.id}/reopen/").status_code == 400  # already active


def test_closed_listing_cannot_be_edited(api, dana):
    listing = make(dana)
    api.post(close_url(listing), {"final_price": "10"}, format="json")
    res = api.patch(f"/api/listings/{listing.id}/", {"price": "1"}, format="json")
    assert res.status_code == 400


def test_sold_listing_hidden_from_others(api, dana, omer):
    listing = make(dana)
    api.post(close_url(listing), {"final_price": "10"}, format="json")
    other = APIClient()
    other.force_authenticate(omer)
    assert other.get(f"/api/listings/{listing.id}/").status_code == 404


def test_filter_my_library_by_status(api, dana):
    sold = make(dana, title="Sold one")
    make(dana, title="Still here")
    services.close_listing(sold, Decimal("5"))
    res = api.get("/api/listings/", {"library": "SELL", "status": "SOLD"})
    assert [b["title"] for b in res.data["results"]] == ["Sold one"]


# ---------------------------------------------------------------- stats


def test_stats_empty_user(api):
    res = api.get(STATS)
    assert res.status_code == 200
    assert res.data == {
        "money_earned": "0.00",
        "money_spent": "0.00",
        "books_sold": 0,
        "books_bought": 0,
        "top_genre": None,
        "active_selling": 0,
        "active_wishlist": 0,
        "drafts": 0,
        "removed": 0,
    }


def test_stats_requires_login(db):
    assert APIClient().get(STATS).status_code == 401


def test_stats_money_and_counts(api, dana, omer):
    services.close_listing(make(dana, "SELL", title="A"), Decimal("40"))
    services.close_listing(
        make(dana, "SELL", title="Series", bundle=["1", "2", "3", "4", "5", "6", "7"]), Decimal("150")
    )
    make(dana, "SELL", title="Not sold yet")  # active: not counted
    services.close_listing(make(dana, "BUY", title="B"), Decimal("25.50"))
    services.close_listing(make(dana, "BUY", title="C"), Decimal("10"))
    services.close_listing(make(omer, "SELL", title="Omer's"), Decimal("999"))  # other user: not counted

    data = api.get(STATS).data
    assert data["money_earned"] == "190.00"
    assert data["money_spent"] == "35.50"
    assert data["books_sold"] == 8  # 1 book + 7-book bundle
    assert data["books_bought"] == 2
    assert data["active_selling"] == 1


def test_stats_reopen_removes_from_totals(api, dana):
    listing = make(dana)
    services.close_listing(listing, Decimal("40"))
    services.reopen_listing(listing)
    data = api.get(STATS).data
    assert data["money_earned"] == "0.00"
    assert data["books_sold"] == 0


def test_top_genre_from_buying_library(dana):
    make(dana, "BUY", genres=("Fantasy", "Classics"))
    services.close_listing(make(dana, "BUY", genres=("Fantasy",)), Decimal("5"))  # bought still counts
    make(dana, "BUY", genres=("Classics",))
    make(dana, "BUY", genres=("Horror",))
    make(dana, "SELL", genres=("Horror",), title="x")  # selling library ignored
    make(dana, "SELL", genres=("Horror",), title="y")
    make(dana, "SELL", genres=("Horror",), title="z")
    # Fantasy 2, Classics 2, Horror 1 -> tie broken alphabetically
    assert services.top_genre(dana) == "Classics"


# ---------------------------------------------------------------- correcting the price later


def final_price_url(listing):
    return f"/api/listings/{listing.id}/final-price/"


@pytest.mark.parametrize("library, status, money", [("SELL", "SOLD", "money_earned"), ("BUY", "BOUGHT", "money_spent")])
def test_the_final_price_can_be_corrected_and_the_stats_follow(api, dana, library, status, money):
    listing = make(dana, library)
    api.post(close_url(listing), {"final_price": "40"}, format="json")
    listing.refresh_from_db()
    closed_at = listing.closed_at
    res = api.post(final_price_url(listing), {"final_price": "25.50"}, format="json")
    assert res.status_code == 200, res.data
    assert (res.data["status"], res.data["final_price"]) == (status, "25.50")
    listing.refresh_from_db()
    assert listing.closed_at == closed_at
    assert api.get(STATS).data[money] == "25.50"


@pytest.mark.parametrize("bad", ["", "-1", "abc", None])
def test_a_corrected_price_must_be_a_price(api, dana, bad):
    listing = make(dana)
    api.post(close_url(listing), {"final_price": "40"}, format="json")
    assert api.post(final_price_url(listing), {"final_price": bad}, format="json").status_code == 400
    listing.refresh_from_db()
    assert listing.final_price == Decimal("40")


@pytest.mark.parametrize("status", ["ACTIVE", "HIDDEN", "DRAFT"])
def test_only_a_closed_book_has_a_final_price(api, dana, status):
    listing = make(dana)
    Listing.objects.filter(pk=listing.pk).update(status=status)
    assert api.post(final_price_url(listing), {"final_price": "10"}, format="json").status_code == 400
    listing.refresh_from_db()
    assert (listing.status, listing.final_price) == (status, None)


def test_nobody_else_can_change_a_final_price(api, omer):
    listing = make(omer)
    services.close_listing(listing, Decimal("40"))
    assert api.post(final_price_url(listing), {"final_price": "1"}, format="json").status_code == 404
    listing.refresh_from_db()
    assert listing.final_price == Decimal("40")


@pytest.mark.parametrize(
    "library, money, books", [("SELL", "money_earned", "books_sold"), ("BUY", "money_spent", "books_bought")]
)
def test_a_deleted_deal_leaves_the_stats(api, dana, library, money, books):
    listing = make(dana, library)
    api.post(close_url(listing), {"final_price": "40"}, format="json")
    assert api.delete(f"/api/listings/{listing.id}/").status_code == 204
    stats = api.get(STATS).data
    assert (stats[money], stats[books]) == ("0.00", 0)


# ---------------------------------------------------------------- traded, not sold for money


@pytest.mark.parametrize(
    "library, status, money, books",
    [
        ("SELL", "SOLD", "money_earned", "books_sold"),
        ("BUY", "BOUGHT", "money_spent", "books_bought"),
    ],
)
def test_a_traded_book_counts_as_a_book_but_not_as_money(api, dana, library, status, money, books):
    listing = make(dana, library)
    res = api.post(close_url(listing), {"traded": True}, format="json")
    assert res.status_code == 200, res.data
    assert (res.data["status"], res.data["traded"], res.data["final_price"]) == (status, True, "0.00")
    stats = api.get(STATS).data
    assert (stats[money], stats[books]) == ("0.00", 1)


def test_a_price_sent_with_a_traded_book_does_not_count(api, dana):
    listing = make(dana)
    assert (
        api.post(close_url(listing), {"traded": True, "final_price": "40"}, format="json").data["final_price"] == "0.00"
    )


def test_a_book_that_was_not_traded_needs_a_price(api, dana):
    listing = make(dana)
    res = api.post(close_url(listing), {"traded": False}, format="json")
    assert res.status_code == 400 and "final_price" in res.data
    listing.refresh_from_db()
    assert listing.status == "ACTIVE"


def test_traded_can_be_corrected_later_and_reopening_clears_it(api, dana):
    listing = make(dana)
    assert api.post(close_url(listing), {"final_price": "40"}, format="json").data["traded"] is False
    assert api.post(final_price_url(listing), {"traded": True}, format="json").data["traded"] is True
    assert api.get(STATS).data["money_earned"] == "0.00"
    res = api.post(final_price_url(listing), {"final_price": "30"}, format="json")
    assert (res.data["traded"], res.data["final_price"]) == (False, "30.00")
    api.post(final_price_url(listing), {"traded": True}, format="json")
    assert api.post(f"/api/listings/{listing.id}/reopen/").data["traded"] is False
