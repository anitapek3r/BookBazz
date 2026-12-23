"""Drafts from a photo of a shelf (docs/spiral/turn-2.md). The tests carry the numbers of the specification's rules."""

import pytest
from django.core.management import call_command
from rest_framework.test import APIClient

from ai.agent import random_suggest
from books import alerts, drafts
from books.models import Listing, WishlistAlert

from .test_listings import api, book_data, dana, fantasy, omer, temp_media  # noqa: F401 (fixtures)

# ruff: noqa: F811 (pytest fixtures imported from test_listings)

URL = "/api/listings/drafts/"
HOBBIT = {"title": "The Hobbit", "author": "J.R.R. Tolkien", "language": "EN"}
UNKNOWN = {"title": "אניגמה", "author": "", "language": ""}


def save(client, *books):
    return client.post(URL, {"books": list(books)}, format="json")


def client_of(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture
def draft(dana):
    return drafts.create_drafts(dana, [HOBBIT])[0]


def test_r15_books_are_saved_as_drafts_in_the_selling_library(api, dana):
    res = save(api, HOBBIT, UNKNOWN)
    assert res.status_code == 201 and res.data == {"created": 2}
    rows = Listing.objects.filter(owner=dana).values_list("title", "author", "language", "library", "status", "price")
    assert set(rows) == {
        ("The Hobbit", "J.R.R. Tolkien", "EN", "SELL", "DRAFT", None),
        ("אניגמה", "", "", "SELL", "DRAFT", None),
    }


def test_my_drafts_are_listed_in_the_order_of_the_shelf_and_can_be_deleted(api):
    save(api, HOBBIT, UNKNOWN)
    listed = api.get("/api/listings/?library=SELL&status=DRAFT").data["results"]
    assert [b["title"] for b in listed] == ["The Hobbit", "אניגמה"]
    assert api.get("/api/listings/?library=SELL&status=ACTIVE").data["count"] == 0
    assert api.delete(f"/api/listings/{listed[0]['id']}/").status_code == 204
    assert api.get("/api/listings/?library=SELL&status=DRAFT").data["count"] == 1


# ------------------------------------------------------------------ R16: only the owner sees a draft


def test_r16_not_in_the_market(draft, omer):
    client = client_of(omer)
    assert client.get("/api/market/").data["count"] == 0
    assert client.get("/api/market/?search=hobbit").data["count"] == 0


def test_r16_not_on_the_public_page(draft, dana, omer):
    client = client_of(omer)
    assert client.get(f"/api/users/{dana.id}/").data["selling_count"] == 0
    assert client.get(f"/api/users/{dana.id}/listings/?library=SELL").data["count"] == 0


def test_r16_not_opened_by_its_address(draft, omer, api):
    assert client_of(omer).get(f"/api/listings/{draft.id}/").status_code == 404
    assert api.get(f"/api/listings/{draft.id}/").status_code == 200


def test_r16_not_changed_by_someone_else(draft, omer):
    client = client_of(omer)
    assert client.delete(f"/api/listings/{draft.id}/").status_code == 404
    assert client.patch(f"/api/listings/{draft.id}/", {"title": "x"}, format="json").status_code == 404


def test_r16_not_suggested_by_bazz(draft, omer):
    assert random_suggest(omer, "ANY", None, [])["suggestions"] == []


@pytest.fixture
def wish(omer, fantasy):
    wish = Listing.objects.create(owner=omer, library="BUY", **HOBBIT)
    wish.genres.add(fantasy)
    return wish


def test_r16_no_wishlist_alert(api, wish):
    save(api, HOBBIT)
    alerts.sync_listing(wish)
    alerts.rebuild_all()
    assert not WishlistAlert.objects.exists()


def test_r16_not_in_a_trade(draft, dana, wish, omer):
    from chat.trades import find_matches

    assert not find_matches(buyer=dana, seller=omer)
    Listing.objects.filter(pk=draft.pk).update(status="ACTIVE")
    assert find_matches(buyer=dana, seller=omer)  # the same book for sale does match


def test_r16_not_in_the_stats(api, draft):
    stats = api.get("/api/profile/stats/").data
    assert (stats["active_selling"], stats["books_sold"], stats["top_genre"]) == (0, 0, None)
    assert stats["drafts"] == 1  # only the number on the owner's own Drafts tab


def test_r16_no_chat_and_no_report(draft, omer):
    client = client_of(omer)
    assert client.post("/api/conversations/", {"listing_id": draft.id}, format="json").status_code in (400, 404)
    report = {"kind": "LISTING", "id": draft.id, "reason": "SPAM"}
    assert client.post("/api/reports/", report, format="json").status_code in (400, 404)


# ------------------------------------------------------------------ R17-R22


@pytest.mark.parametrize(
    ("method", "path", "data"),
    [("post", "close/", {"final_price": "10"}), ("post", "reopen/", {}), ("patch", "", {"price": "10"})],
)
def test_r17_a_draft_cant_be_put_up_for_sale(api, draft, method, path, data):
    res = getattr(api, method)(f"/api/listings/{draft.id}/{path}", data, format="json")
    assert res.status_code == 400 and "This book is a draft" in str(res.data)
    draft.refresh_from_db()
    assert draft.status == "DRAFT"


@pytest.mark.parametrize(
    "bad",
    [
        {**HOBBIT, "title": "  "},
        {"author": "Nobody"},
        {**HOBBIT, "title": "T" * 201},
        {**HOBBIT, "author": "A" * 121},
        {**HOBBIT, "language": "KLINGON"},
    ],
)
def test_r18_r19_one_bad_book_saves_nothing(api, bad):
    assert save(api, HOBBIT, bad).status_code == 400
    assert not Listing.objects.exists()


def test_r19_between_1_and_40_books(api):
    assert save(api).status_code == 400
    assert save(api, *[HOBBIT] * 41).status_code == 400
    assert not Listing.objects.exists()
    assert save(api, *[HOBBIT] * 40).data == {"created": 40}


def test_r19_needs_login(client):
    assert client.post(URL).status_code == 401


def test_r20_two_volumes_with_the_same_title(api):
    assert save(api, HOBBIT, HOBBIT).data == {"created": 2}


def test_r21_books_i_already_have_are_marked(api, dana, omer, fantasy):
    api.post("/api/listings/", book_data(fantasy), format="multipart")  # The Hobbit, for sale
    drafts.create_drafts(dana, [UNKNOWN])
    drafts.create_drafts(omer, [{"title": "Emma", "author": "Jane Austen", "language": "EN"}])
    Listing.objects.create(owner=dana, library="BUY", title="Dune", author="Frank Herbert", language="EN")
    sold = {"title": "Ulysses", "author": "James Joyce", "language": "EN"}
    Listing.objects.create(owner=dana, library="SELL", status="SOLD", **sold)
    asked = [
        ("THE HOBBIT", "JRR Tolkien", True),  # capitals and dots don't matter
        ("The Hobbit", "", True),  # the author wasn't read: maybe the same book
        ("The Hobbit", "Someone Else", False),
        ("אניגמה", "מיכאל בר זוהר", True),  # my draft has no author
        ("Emma", "Jane Austen", False),  # someone else's
        ("Dune", "Frank Herbert", False),  # I only wish for it
        ("Ulysses", "James Joyce", False),  # I sold it, this is another copy
    ]
    marked = drafts.mark_owned(dana, [{"title": t, "author": a, "language": ""} for t, a, _ in asked])
    assert [(b["title"], b["author"], b["owned"]) for b in marked] == asked


def test_r22_at_most_200_drafts(api, dana, monkeypatch):
    assert drafts.MAX_DRAFTS == 200
    monkeypatch.setattr(drafts, "MAX_DRAFTS", 3)
    assert save(api, HOBBIT, HOBBIT).status_code == 201
    res = save(api, HOBBIT, HOBBIT)
    assert res.status_code == 400 and "at most 3 drafts" in res.data["detail"]
    assert Listing.objects.count() == 2
    assert save(api, HOBBIT).status_code == 201


def test_messages_in_hebrew(api, draft):
    res = api.post(f"/api/listings/{draft.id}/reopen/", headers={"Accept-Language": "he"})
    assert "טיוטה" in str(res.data)


def test_r25_drafts_of_the_demo_readers_go_when_the_site_starts(dana, django_user_model):
    call_command("seed_demo")
    noa = django_user_model.objects.get(email="noa@demo.bookbazz.app")
    before = Listing.objects.count()
    drafts.create_drafts(noa, [HOBBIT])
    mine = drafts.create_drafts(dana, [HOBBIT])[0]
    call_command("seed_demo")
    assert Listing.objects.filter(status="DRAFT").get() == mine  # a real reader's drafts stay
    assert Listing.objects.count() == before + 1
