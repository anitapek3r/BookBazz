"""Pickup cities: OpenStreetMap search (mocked), adding/removing cities, and the Market "near a city" filter."""

import json
from decimal import Decimal
from unittest import mock

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from rest_framework.test import APIClient

from books.models import Genre, Listing
from users import places
from users.models import MAX_PICKUP_CITIES, PickupCity

User = get_user_model()
CITIES = "/api/profile/cities/"
SEARCH = "/api/places/search/"
MARKET = "/api/market/"

HAIFA = {"name": "Haifa", "full_name": "Haifa, Haifa District, Israel", "latitude": "32.794", "longitude": "34.9896"}
TEL_AVIV = {"name": "Tel Aviv", "full_name": "Tel Aviv-Yafo, Israel", "latitude": "32.0853", "longitude": "34.7818"}

NOMINATIM_REPLY = [
    {
        "lat": "32.7940",
        "lon": "34.9896",
        "addresstype": "city",
        "name": "Haifa",
        "display_name": "Haifa, Haifa District, Israel",
        "address": {"city": "Haifa"},
    },
    {
        "lat": "32.80",
        "lon": "35.00",
        "addresstype": "road",
        "name": "Haifa Road",
        "display_name": "Haifa Road, Somewhere",
        "address": {"road": "Haifa Road"},
    },
]


@pytest.fixture(autouse=True)
def clear_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def dana(db):
    return User.objects.create_user(email="dana@example.com", password="x-Strong-pass-1", display_name="Dana")


@pytest.fixture
def eli(db):
    return User.objects.create_user(email="eli@example.com", password="x-Strong-pass-1", display_name="Eli")


def client_for(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


def sell(owner, title):
    listing = Listing.objects.create(
        owner=owner, library="SELL", title=title, author="Someone", condition="GOOD", language="EN", price=Decimal("30")
    )
    listing.genres.set(Genre.objects.filter(name="Fantasy"))
    return listing


class FakeResponse:
    def __init__(self, data):
        self.body = json.dumps(data).encode()

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


# ------------------------------------------------------------------ search


def test_search_returns_only_cities_and_caches(dana):
    with mock.patch("urllib.request.urlopen", return_value=FakeResponse(NOMINATIM_REPLY)) as urlopen:
        first = client_for(dana).get(SEARCH, {"q": "haifa"})
        second = client_for(dana).get(SEARCH, {"q": "Haifa"})
    assert first.status_code == 200
    assert first.data["results"] == [
        {"name": "Haifa", "full_name": "Haifa, Haifa District, Israel", "latitude": 32.794, "longitude": 34.9896}
    ]
    assert second.data == first.data
    assert urlopen.call_count == 1  # second search came from the cache
    request = urlopen.call_args.args[0]
    assert "nominatim.openstreetmap.org" in request.full_url
    assert "BookBazz" in request.headers["User-agent"]


def test_search_needs_two_letters(dana):
    assert client_for(dana).get(SEARCH, {"q": "h"}).status_code == 400


def test_search_unavailable_is_503(dana):
    import urllib.error

    with mock.patch("urllib.request.urlopen", side_effect=urllib.error.URLError("down")):
        assert client_for(dana).get(SEARCH, {"q": "haifa"}).status_code == 503


def test_search_requires_login(db):
    assert APIClient().get(SEARCH, {"q": "haifa"}).status_code == 401


# ------------------------------------------------------------------ my cities


def test_add_list_delete_city(dana):
    client = client_for(dana)
    created = client.post(CITIES, HAIFA, format="json")
    assert created.status_code == 201
    assert client.get(CITIES).data[0]["name"] == "Haifa"
    assert client.delete(f"{CITIES}{created.data['id']}/").status_code == 204
    assert client.get(CITIES).data == []


def test_same_city_twice_rejected(dana):
    client = client_for(dana)
    client.post(CITIES, HAIFA, format="json")
    assert client.post(CITIES, {**HAIFA, "name": "haifa"}, format="json").status_code == 400


def test_max_five_cities(dana):
    client = client_for(dana)
    for i in range(MAX_PICKUP_CITIES):
        assert client.post(CITIES, {**HAIFA, "name": f"Town {i}"}, format="json").status_code == 201
    assert client.post(CITIES, {**HAIFA, "name": "One too many"}, format="json").status_code == 400


def test_cannot_delete_someone_elses_city(dana, eli):
    city = PickupCity.objects.create(user=eli, **HAIFA)
    assert client_for(dana).delete(f"{CITIES}{city.id}/").status_code == 404


def test_cities_on_public_profile_and_listing_cards(dana, eli):
    PickupCity.objects.create(user=dana, **HAIFA)
    PickupCity.objects.create(user=dana, **TEL_AVIV)
    sell(dana, "The Hobbit")
    client = client_for(eli)
    assert client.get(f"/api/users/{dana.id}/").data["pickup_cities"] == ["Haifa", "Tel Aviv"]
    card = client.get(MARKET).data["results"][0]
    assert card["owner"]["pickup_cities"] == ["Haifa", "Tel Aviv"]


# ------------------------------------------------------------------ market "near"


def test_market_near_filter(dana, eli):
    me = User.objects.create_user(email="me@example.com", password="x-Strong-pass-1", display_name="Me")
    PickupCity.objects.create(user=dana, **HAIFA)
    PickupCity.objects.create(user=eli, **TEL_AVIV)
    sell(dana, "Haifa book")
    sell(eli, "Tel Aviv book")
    client = client_for(me)

    near_haifa = client.get(MARKET, {"near_lat": 32.81, "near_lon": 34.98, "radius_km": 10})
    assert [r["title"] for r in near_haifa.data["results"]] == ["Haifa book"]

    wide = client.get(MARKET, {"near_lat": 32.81, "near_lon": 34.98, "radius_km": 150})
    assert {r["title"] for r in wide.data["results"]} == {"Haifa book", "Tel Aviv book"}

    nowhere = client.get(MARKET, {"near_lat": 29.55, "near_lon": 34.95, "radius_km": 10})  # Eilat
    assert nowhere.data["results"] == []


@pytest.mark.parametrize(
    "params",
    [
        {"near_lat": "abc", "near_lon": 34.9},
        {"near_lat": 32.8},
        {"near_lat": 32.8, "near_lon": 34.9, "radius_km": 0},
        {"near_lat": 32.8, "near_lon": 34.9, "radius_km": 999},
    ],
)
def test_market_near_filter_validation(dana, params):
    assert client_for(dana).get(MARKET, params).status_code == 400


def test_distance_km():
    # Haifa -> Tel Aviv is about 81 km in a straight line
    assert 75 < places.distance_km(32.794, 34.9896, 32.0853, 34.7818) < 90
