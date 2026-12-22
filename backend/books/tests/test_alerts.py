"""Wishlist alerts: "a book from your wishlist is for sale" (books/alerts.py, /api/alerts/)."""

from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from books import alerts, services
from books.models import BundleItem, Genre, Listing, WishlistAlert

User = get_user_model()


@pytest.fixture
def noa(db):
    return User.objects.create_user(email="noa@example.com", password="x-Strong-pass-1", display_name="Noa", gender="F")


@pytest.fixture
def dan(db):
    return User.objects.create_user(email="dan@example.com", password="x-Strong-pass-1", display_name="Dan", gender="M")


def api_for(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


def make(owner, title, library="SELL", bundle=None, sync=True):
    """A listing straight in the DB (+ alerts worked out, like the API does after saving)."""
    listing = Listing.objects.create(
        owner=owner,
        library=library,
        title=title,
        author="Someone",
        condition="GOOD" if library == "SELL" else "",
        language="EN",
        price=Decimal("40") if library == "SELL" else None,
        is_bundle=bool(bundle),
    )
    listing.genres.set(Genre.objects.filter(name="Fantasy"))
    for i, item in enumerate(bundle or []):
        BundleItem.objects.create(listing=listing, title=item, position=i)
    if sync:
        alerts.sync_listing(listing)
    return listing


def wished(user):
    return sorted(
        (a.wish.title, a.listing.title, a.in_bundle, a.matched_title) for a in WishlistAlert.objects.filter(user=user)
    )


# ---------------------------------------------------------------- matching


def test_book_for_sale_alerts_whoever_wishes_for_it(noa, dan):
    make(noa, "Dune", library="BUY")
    make(dan, "Dune")
    make(dan, "Emma")
    assert wished(noa) == [("Dune", "Dune", False, "")]
    assert wished(dan) == []


def test_new_wish_finds_books_already_for_sale(noa, dan):
    make(dan, "Dune")
    make(noa, "Dune", library="BUY")
    assert wished(noa) == [("Dune", "Dune", False, "")]


def test_titles_match_ignoring_capitals_accents_and_symbols(noa, dan):
    make(noa, "Harry Potter and the Sorcerer's Stone", library="BUY")
    make(noa, "Cien años de soledad", library="BUY")
    make(dan, "harry potter and the sorcerers stone")
    make(dan, "CIEN ANOS DE SOLEDAD")
    assert len(wished(noa)) == 2


def test_a_wished_book_inside_a_bundle_for_sale(noa, dan):
    make(noa, "The Two Towers", library="BUY")
    make(dan, "The Lord of the Rings", bundle=["The Fellowship of the Ring", "The Two Towers"])
    assert wished(noa) == [("The Two Towers", "The Lord of the Rings", True, "The Two Towers")]


def test_a_wish_also_finds_a_bundle_already_for_sale(noa, dan):
    make(dan, "The Lord of the Rings", bundle=["The Fellowship of the Ring", "The Two Towers"])
    make(noa, "the two towers", library="BUY")
    assert wished(noa) == [("the two towers", "The Lord of the Rings", True, "The Two Towers")]


def test_wished_bundle_matches_only_a_bundle_with_that_series_name(noa, dan):
    make(noa, "Harry Potter", library="BUY", bundle=["Book 1", "Book 2"])
    make(dan, "Harry Potter")  # a single book called "Harry Potter" is not the series
    assert wished(noa) == []
    make(dan, "harry potter", bundle=["Stone", "Chamber"])
    assert wished(noa) == [("Harry Potter", "harry potter", False, "")]


def test_never_my_own_books(noa):
    make(noa, "Dune", library="BUY")
    make(noa, "Dune")
    assert wished(noa) == []


def test_an_author_inside_a_bundle_is_not_a_title_match(noa, dan):
    make(noa, "Tolkien", library="BUY")
    offer = make(dan, "Middle-earth", bundle=["The Hobbit", "Silmarillion"])
    BundleItem.objects.filter(listing=offer).update(author="Tolkien")
    offer.save()
    alerts.sync_listing(offer)
    assert wished(noa) == []


# ---------------------------------------------------------------- keeping alerts in sync


def test_sold_or_bought_removes_the_alert_and_reopen_brings_it_back(noa, dan):
    wish = make(noa, "Dune", library="BUY")
    offer = make(dan, "Dune")
    services.close_listing(offer, Decimal("30"))
    assert wished(noa) == []
    services.reopen_listing(offer)
    assert len(wished(noa)) == 1
    services.close_listing(wish, Decimal("30"))  # Noa got it elsewhere
    assert wished(noa) == []


def test_deleting_either_book_removes_the_alert(noa, dan):
    make(noa, "Dune", library="BUY")
    offer = make(dan, "Dune")
    api_for(dan).delete(f"/api/listings/{offer.id}/")
    assert wished(noa) == []


def test_api_create_and_edit_keep_alerts_up_to_date(noa, dan):
    make(dan, "Dune")
    genre = Genre.objects.get(name="Fantasy")
    res = api_for(noa).post(
        "/api/listings/",
        {"library": "BUY", "title": "dune", "author": "someone", "language": "EN", "genres": [genre.id]},
    )
    assert res.status_code == 201, res.data
    assert len(wished(noa)) == 1  # already for sale
    res = api_for(noa).patch(f"/api/listings/{res.data['id']}/", {"title": "Emma"}, format="json")
    assert res.status_code == 200, res.data
    assert wished(noa) == []  # no longer the same book


def test_rebuild_all_for_existing_books(noa, dan):
    make(noa, "Dune", library="BUY", sync=False)
    make(dan, "Dune", sync=False)
    assert wished(noa) == []
    assert alerts.rebuild_all() == 1
    assert alerts.rebuild_all() == 0  # nothing new the second time
    assert len(wished(noa)) == 1


# ---------------------------------------------------------------- API + live push


def test_alerts_api_list_and_mark_read(noa, dan):
    make(noa, "Dune", library="BUY")
    make(noa, "Emma", library="BUY")
    make(dan, "Dune")
    make(dan, "Emma")
    client = api_for(noa)
    data = client.get("/api/alerts/").data
    assert data["unseen_count"] == 2
    first = data["results"][0]
    assert first["listing"]["title"] == "Emma"  # newest first
    assert first["listing"]["owner"] == {"id": dan.id, "display_name": "Dan", "gender": "M", "pickup_cities": []}
    assert first["wish"]["title"] == "Emma" and first["seen"] is False
    assert client.post("/api/alerts/read/", {"ids": [first["id"]]}, format="json").data == {"unseen_count": 1}
    assert client.post("/api/alerts/read/", {}, format="json").data == {"unseen_count": 0}
    assert all(a["seen"] for a in client.get("/api/alerts/").data["results"])
    for wrong in ({"ids": "all"}, {"ids": [10**30]}, [1]):  # a clear error, never a crash
        assert client.post("/api/alerts/read/", wrong, format="json").status_code == 400


def test_alerts_are_private(noa, dan):
    make(noa, "Dune", library="BUY")
    make(dan, "Dune")
    data = api_for(dan).get("/api/alerts/").data
    assert data == {"unseen_count": 0, "results": []}
    api_for(dan).post("/api/alerts/read/", {}, format="json")  # can't mark Noa's
    assert api_for(noa).get("/api/alerts/").data["unseen_count"] == 1
    assert APIClient().get("/api/alerts/").status_code == 401


def test_new_alert_is_pushed_live_to_the_wisher(noa, dan, monkeypatch, django_capture_on_commit_callbacks):
    sent = []

    class FakeLayer:
        async def group_send(self, group, event):
            sent.append((group, event))

    monkeypatch.setattr("channels.layers.get_channel_layer", lambda: FakeLayer())
    make(noa, "Dune", library="BUY")
    with django_capture_on_commit_callbacks(execute=True):
        make(dan, "Dune")
    assert [group for group, _ in sent] == [f"user_{noa.id}"]
    event = sent[0][1]
    assert event["type"] == "alert.new" and event["unseen_count"] == 1
    assert event["alert"]["listing"]["title"] == "Dune"


# ---------------------------------------------------------------- deleting alerts


def test_delete_one_alert(noa, dan):
    make(noa, "Dune", library="BUY")
    make(noa, "Emma", library="BUY")
    make(dan, "Dune")
    make(dan, "Emma")
    client = api_for(noa)
    first, second = client.get("/api/alerts/").data["results"]
    assert client.delete(f"/api/alerts/{first['id']}/").data == {"unseen_count": 1}
    data = client.get("/api/alerts/").data
    assert [a["id"] for a in data["results"]] == [second["id"]] and data["unseen_count"] == 1
    assert client.delete(f"/api/alerts/{first['id']}/").status_code == 404  # already deleted


def test_clear_all_alerts(noa, dan):
    make(noa, "Dune", library="BUY")
    make(noa, "Emma", library="BUY")
    make(dan, "Dune")
    make(dan, "Emma")
    client = api_for(noa)
    assert client.delete("/api/alerts/").data == {"unseen_count": 0}
    assert client.get("/api/alerts/").data == {"unseen_count": 0, "results": []}


def test_deleted_alert_stays_deleted_when_the_books_change(noa, dan):
    """Editing either book works the alerts out again: a deleted one must not come back for the same pair."""
    wish = make(noa, "Dune", library="BUY")
    offer = make(dan, "Dune")
    client = api_for(noa)
    alert_id = client.get("/api/alerts/").data["results"][0]["id"]
    client.delete(f"/api/alerts/{alert_id}/")
    offer.price = Decimal("35")
    offer.save()
    alerts.sync_listing(offer)
    alerts.sync_listing(wish)
    assert alerts.rebuild_all() == 0
    assert client.get("/api/alerts/").data["results"] == []
    # sold and listed again later = a new match -> a new alert
    services.close_listing(offer, Decimal("30"))
    services.reopen_listing(offer)
    assert len(client.get("/api/alerts/").data["results"]) == 1


def test_cant_delete_someone_elses_alert(noa, dan):
    make(noa, "Dune", library="BUY")
    make(dan, "Dune")
    alert_id = api_for(noa).get("/api/alerts/").data["results"][0]["id"]
    assert api_for(dan).delete(f"/api/alerts/{alert_id}/").status_code == 404
    api_for(dan).delete("/api/alerts/")  # clears only Dan's (none)
    assert api_for(noa).get("/api/alerts/").data["unseen_count"] == 1
