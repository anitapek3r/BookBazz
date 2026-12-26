"""Drafts from a photo of a shelf (docs/spiral/turn-2.md and turn-3.md). The tests carry the numbers of the rules."""

import pytest
from django.core.management import call_command
from rest_framework.test import APIClient

from ai.agent import random_suggest
from books import alerts, drafts
from books.models import Listing, ListingPhoto, WishlistAlert

from .test_listings import api, book_data, dana, fantasy, omer, photo, temp_media  # noqa: F401 (fixtures)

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


def finish(draft, genre):
    """Give a draft everything a book for sale has, without publishing it."""
    ListingPhoto.objects.create(listing=draft, image=photo())
    draft.genres.add(genre)
    draft.condition, draft.price = "GOOD", 35
    draft.save()
    return draft


@pytest.fixture(params=["just saved", "finished"])
def draft(request, dana, fantasy):
    """Every test with a draft also runs with a finished one, which looks almost like a book for sale (R30)."""
    draft = drafts.create_drafts(dana, [HOBBIT])[0]
    return finish(draft, fantasy) if request.param == "finished" else draft


@pytest.fixture
def bare(dana):
    return drafts.create_drafts(dana, [HOBBIT])[0]


def test_the_answer_has_the_ids_in_the_order_of_the_books(api):
    ids = save(api, HOBBIT, UNKNOWN).data["ids"]
    assert [Listing.objects.get(pk=pk).title for pk in ids] == [HOBBIT["title"], UNKNOWN["title"]]


def test_r15_books_are_saved_as_drafts_in_the_selling_library(api, dana):
    res = save(api, HOBBIT, UNKNOWN)
    assert res.status_code == 201 and res.data["created"] == 2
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
    [("post", "close/", {"final_price": "10"}), ("post", "reopen/", {})],
)
def test_r17_r38_a_draft_cant_be_sold_or_reopened(api, draft, method, path, data):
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
    assert save(api, *[HOBBIT] * 40).data["created"] == 40


def test_r19_needs_login(client):
    assert client.post(URL).status_code == 401


def test_r20_two_volumes_with_the_same_title(api):
    assert save(api, HOBBIT, HOBBIT).data["created"] == 2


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


# ------------------------------------------------------------------ turn 3: finish and publish


def url(draft, path=""):
    return f"/api/listings/{draft.id}/{path}"


def the_rest(genre, **changes):
    """What the seller fills in, besides the photo."""
    return {"condition": "GOOD", "price": "35.00", "genres": [genre.id], **changes}


def test_r27_r28_a_draft_is_edited_and_stays_a_draft(api, bare, fantasy):
    res = api.patch(url(bare), {"title": "Emma", "author": "", "language": "", "price": None}, format="json")
    assert res.status_code == 200 and (res.data["title"], res.data["status"]) == ("Emma", "DRAFT")
    res = api.patch(url(bare), the_rest(fantasy, isbn="978-0-261-10221-7", details="Signed"), format="json")
    assert res.status_code == 200 and res.data["genre_names"] == ["Fantasy"] and res.data["photos"] == []
    bare.refresh_from_db()
    assert (bare.status, bare.price, bare.isbn, bare.details) == ("DRAFT", 35, "9780261102217", "Signed")
    assert api.patch(url(bare), {"genres": []}, format="json").data["genre_names"] == []


@pytest.mark.parametrize(
    "bad", [{"title": " "}, {"price": "-1"}, {"condition": "SHINY"}, {"genres": [0]}, {"isbn": "1"}]
)
def test_r28_what_is_filled_in_must_be_valid(api, bare, bad):
    res = api.patch(url(bare), {"details": "changed", **bad}, format="json")
    assert res.status_code == 400 and list(res.data) == list(bad)
    bare.refresh_from_db()
    assert bare.details == ""


def test_r28_the_status_and_library_cant_be_changed_this_way(api, bare):
    api.patch(url(bare), {"status": "ACTIVE", "library": "BUY", "is_bundle": True}, format="json")
    bare.refresh_from_db()
    assert (bare.status, bare.library, bare.is_bundle) == ("DRAFT", "SELL", False)


def test_r29_publish_saves_the_form_and_puts_the_book_up_for_sale(api, bare, fantasy, omer):
    assert api.post(url(bare, "photos/"), {"image": photo()}, format="multipart").status_code == 201
    res = api.post(url(bare, "publish/"), the_rest(fantasy, title="The Hobbit, 2nd edition"), format="json")
    assert res.status_code == 200 and res.data["status"] == "ACTIVE" and len(res.data["photos"]) == 1
    (book,) = client_of(omer).get("/api/market/?search=hobbit").data["results"]
    assert (book["title"], book["price"], book["genre_names"]) == ("The Hobbit, 2nd edition", "35.00", ["Fantasy"])


def test_r29_everything_that_is_missing_is_named_at_once(api, dana):
    draft = drafts.create_drafts(dana, [UNKNOWN])[0]
    res = api.post(url(draft, "publish/"), {"title": "Emma"}, format="json")
    assert res.status_code == 400
    assert set(res.data) == {"author", "condition", "language", "price", "genres", "photos"}
    draft.refresh_from_db()
    assert (draft.status, draft.title) == ("DRAFT", UNKNOWN["title"])


@pytest.mark.parametrize("name", ["title", "author", "condition", "language", "price", "genres"])
def test_r29_an_emptied_field_stops_the_publishing(api, bare, fantasy, name):
    finish(bare, fantasy)
    empty = {"price": None, "genres": []}.get(name, "")
    res = api.post(url(bare, "publish/"), {"details": "changed", name: empty}, format="json")
    assert res.status_code == 400 and list(res.data) == [name]
    bare.refresh_from_db()
    assert (bare.status, bare.details) == ("DRAFT", "")
    assert bare.genres.exists()


def test_r27_r31_only_my_own_drafts_and_only_once(api, bare, fantasy, omer, client):
    finish(bare, fantasy)
    assert client.post(url(bare, "publish/")).status_code == 401
    assert client_of(omer).post(url(bare, "publish/"), {}, format="json").status_code == 404
    assert api.post(url(bare, "publish/"), {}, format="json").status_code == 200
    assert client_of(omer).post(url(bare, "publish/"), {}, format="json").status_code == 403  # now they can see it
    res = api.post(url(bare, "publish/"), {"price": "1"}, format="json")
    assert res.status_code == 400 and "isn't a draft" in str(res.data["detail"])
    bare.refresh_from_db()
    assert bare.price == 35


def test_r32_the_alert_comes_when_the_book_is_published(api, bare, fantasy, wish):
    finish(bare, fantasy)
    api.patch(url(bare), {"details": "Signed"}, format="json")
    assert not WishlistAlert.objects.exists()
    api.post(url(bare, "publish/"), {}, format="json")
    assert WishlistAlert.objects.get().listing == bare


def test_r32_a_published_book_is_edited_and_sold_like_the_others(api, bare, fantasy):
    finish(bare, fantasy)
    api.post(url(bare, "publish/"), {}, format="json")
    assert api.patch(url(bare), {"price": None}, format="json").status_code == 400  # a book for sale needs a price
    assert api.patch(url(bare), {"price": "20"}, format="json").status_code == 200
    assert api.post(url(bare, "close/"), {"final_price": "20"}, format="json").data["status"] == "SOLD"


def test_r33_new_from_the_moment_it_is_published(api, bare, fantasy, omer):
    finish(bare, fantasy)
    api.post("/api/listings/", book_data(fantasy, title="Added after the draft"), format="multipart")
    api.post(url(bare, "publish/"), {}, format="json")
    newest = client_of(omer).get("/api/market/?ordering=newest").data["results"]
    assert [b["title"] for b in newest] == ["The Hobbit", "Added after the draft"]


def test_r37_a_draft_can_lose_its_only_photo_but_a_book_for_sale_cant(api, bare, fantasy):
    finish(bare, fantasy)
    path = url(bare, f"photos/{bare.photos.get().id}/")
    assert api.delete(path).status_code == 204
    api.post(url(bare, "photos/"), {"image": photo()}, format="multipart")
    api.post(url(bare, "publish/"), {}, format="json")
    assert api.delete(url(bare, f"photos/{bare.photos.get().id}/")).status_code == 400


def test_publish_messages_in_hebrew(api, bare):
    res = api.post(url(bare, "publish/"), {}, format="json", headers={"Accept-Language": "he"})
    assert res.data["price"] == ["חסר מחיר."]
