"""Public profiles: click a user's name -> see their active Selling library and Buying library (wishlist)."""

from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from books import services
from books.models import Genre, Listing

User = get_user_model()


@pytest.fixture
def sara(db):
    return User.objects.create_user(email="sara@example.com", password="x-Strong-pass-1", display_name="Sara")


@pytest.fixture
def ben_client(db):
    ben = User.objects.create_user(email="ben@example.com", password="x-Strong-pass-1", display_name="Ben")
    client = APIClient()
    client.force_authenticate(ben)
    return client


def make(owner, title, library="SELL", author="Someone"):
    listing = Listing.objects.create(
        owner=owner,
        library=library,
        title=title,
        author=author,
        condition="GOOD",
        language="EN",
        price=Decimal("20"),
    )
    listing.genres.set(Genre.objects.filter(name="Fantasy"))
    return listing


def titles(res):
    return [r["title"] for r in res.data["results"]]


def test_public_profile_hides_email(ben_client, sara):
    make(sara, "Dune")
    make(sara, "Emma", library="BUY")
    make(sara, "Ulysses", library="BUY")
    services.close_listing(make(sara, "Sold one"), Decimal("5"))

    res = ben_client.get(f"/api/users/{sara.id}/")
    assert res.status_code == 200
    assert res.data["display_name"] == "Sara"
    assert res.data["selling_count"] == 1  # sold listing not counted
    assert res.data["wishlist_count"] == 2
    assert "email" not in res.data


def test_unknown_user_404(ben_client):
    assert ben_client.get("/api/users/9999/").status_code == 404
    assert ben_client.get("/api/users/9999/listings/").status_code == 404


def test_see_someones_selling_and_buying_library(ben_client, sara):
    make(sara, "Dune")
    make(sara, "Emma", library="BUY")
    services.close_listing(make(sara, "Old sale"), Decimal("5"))
    services.close_listing(make(sara, "Old buy", library="BUY"), Decimal("5"))

    assert titles(ben_client.get(f"/api/users/{sara.id}/listings/", {"library": "SELL"})) == ["Dune"]
    assert titles(ben_client.get(f"/api/users/{sara.id}/listings/", {"library": "BUY"})) == ["Emma"]
    # default library is SELL
    assert titles(ben_client.get(f"/api/users/{sara.id}/listings/")) == ["Dune"]


def test_public_library_sorting(ben_client, sara):
    make(sara, "banana", library="BUY", author="Zed")
    make(sara, "Apple", library="BUY", author="amy")
    url = f"/api/users/{sara.id}/listings/"
    assert titles(ben_client.get(url, {"library": "BUY", "ordering": "title"})) == ["Apple", "banana"]
    assert titles(ben_client.get(url, {"library": "BUY", "ordering": "-author"})) == ["banana", "Apple"]


def test_bad_params(ben_client, sara):
    url = f"/api/users/{sara.id}/listings/"
    assert ben_client.get(url, {"library": "X"}).status_code == 400
    assert ben_client.get(url, {"ordering": "price"}).status_code == 400


def test_open_a_wishlist_book_but_not_closed_history(ben_client, sara):
    wish = make(sara, "Emma", library="BUY")
    bought = make(sara, "Bought", library="BUY")
    services.close_listing(bought, Decimal("5"))
    assert ben_client.get(f"/api/listings/{wish.id}/").status_code == 200
    assert ben_client.get(f"/api/listings/{bought.id}/").status_code == 404


def test_requires_login(sara):
    assert APIClient().get(f"/api/users/{sara.id}/").status_code == 401
    assert APIClient().get(f"/api/users/{sara.id}/listings/").status_code == 401
