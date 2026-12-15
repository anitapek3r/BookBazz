import io
import json
import shutil
import tempfile

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from rest_framework.test import APIClient

from books.models import Genre, Listing

User = get_user_model()
URL = "/api/listings/"


@pytest.fixture(autouse=True)
def temp_media(settings):
    media = tempfile.mkdtemp()
    settings.MEDIA_ROOT = media
    yield
    shutil.rmtree(media, ignore_errors=True)


def photo(name="cover.png"):
    buf = io.BytesIO()
    Image.new("RGB", (10, 10), "orange").save(buf, format="PNG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/png")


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


@pytest.fixture
def fantasy(db):
    return Genre.objects.get(name="Fantasy")


def book_data(genre, n_photos=1, **overrides):
    data = {
        "library": "SELL",
        "title": "The Hobbit",
        "author": "J.R.R. Tolkien",
        "condition": "GOOD",
        "language": "EN",
        "genres": [genre.id],
        "price": "35.00",
        "uploaded_photos": [photo(f"p{i}.png") for i in range(n_photos)],
    }
    data.update(overrides)
    return data


def create(api, genre, **kw):
    return api.post(URL, book_data(genre, **kw), format="multipart")


# ---------------------------------------------------------------- genres


@pytest.mark.django_db
def test_genres_are_seeded_and_public():
    res = APIClient().get("/api/genres/")
    assert res.status_code == 200
    assert "Fantasy" in [g["name"] for g in res.data]


# ---------------------------------------------------------------- create


def test_create_book_with_photos(api, fantasy, dana):
    res = create(api, fantasy, n_photos=3, details="Small coffee stain on page 3", isbn="978-0-261-10295-4")
    assert res.status_code == 201, res.data
    assert res.data["owner"]["display_name"] == "Dana"
    assert len(res.data["photos"]) == 3
    assert res.data["genre_names"] == ["Fantasy"]
    assert res.data["status"] == "ACTIVE"
    assert res.data["book_count"] == 1
    assert res.data["isbn"] == "9780261102954"
    assert Listing.objects.get().owner == dana


def test_create_requires_at_least_one_photo(api, fantasy):
    res = create(api, fantasy, n_photos=0)
    assert res.status_code == 400
    assert "uploaded_photos" in res.data


def test_create_rejects_more_than_ten_photos(api, fantasy):
    res = create(api, fantasy, n_photos=11)
    assert res.status_code == 400
    assert "uploaded_photos" in res.data


def test_wishlist_photos_are_optional_cover_from_open_library(api, fantasy, monkeypatch):
    from books import covers

    seen = []

    def fake_search(params):
        seen.append(params)
        return 8231856 if params.get("title") == "The Hobbit" else None

    monkeypatch.setattr(covers, "_search_cover_id", fake_search)
    res = create(api, fantasy, library="BUY", n_photos=0)
    assert res.status_code == 201
    listing = api.get(f"{URL}{res.data['id']}/").data
    assert listing["photos"] == []
    assert listing["cover_url"] == "https://covers.openlibrary.org/b/id/8231856-L.jpg"
    assert seen == [{"title": "The Hobbit", "author": "J.R.R. Tolkien"}]
    # a book for sale still needs a photo, and gets no Open Library cover
    assert create(api, fantasy, library="SELL", n_photos=0).status_code == 400


def test_wishlist_cover_follows_title_change(api, fantasy, monkeypatch):
    from books import covers

    monkeypatch.setattr(covers, "_search_cover_id", lambda p: {"Dune": 11, "The Hobbit": 22}.get(p.get("title")))
    created = create(api, fantasy, library="BUY", n_photos=0).data
    assert created["cover_url"].endswith("/22-L.jpg")
    updated = api.patch(f"{URL}{created['id']}/", {"title": "Dune"}, format="json").data
    assert updated["cover_url"].endswith("/11-L.jpg")


def test_wishlist_photo_beats_open_library_cover_on_cards(api, fantasy, omer, monkeypatch):
    from books import covers

    monkeypatch.setattr(covers, "_search_cover_id", lambda p: 5)
    with_photo = create(api, fantasy, library="BUY", n_photos=1).data
    without = create(api, fantasy, library="BUY", n_photos=0, title="Another").data
    other = APIClient()
    other.force_authenticate(omer)
    cards = {
        c["id"]: c
        for c in other.get(f"/api/users/{with_photo['owner']['id']}/listings/", {"library": "BUY"}).data["results"]
    }
    assert "/media/" in cards[with_photo["id"]]["cover_photo"]
    assert cards[without["id"]]["cover_photo"] == "https://covers.openlibrary.org/b/id/5-L.jpg"


def test_wishlist_photo_can_be_removed_completely(api, fantasy):
    listing = create(api, fantasy, library="BUY", n_photos=1).data
    photo_id = listing["photos"][0]["id"]
    assert api.delete(f"{URL}{listing['id']}/photos/{photo_id}/").status_code == 204


@pytest.mark.parametrize("field", ["title", "author", "condition", "language", "genres", "price", "library"])
def test_required_fields(api, fantasy, field):
    data = book_data(fantasy)
    data.pop(field)
    res = api.post(URL, data, format="multipart")
    assert res.status_code == 400
    assert field in res.data


def test_rejects_non_image_file(api, fantasy):
    fake = SimpleUploadedFile("virus.png", b"not an image", content_type="image/png")
    res = api.post(URL, book_data(fantasy, uploaded_photos=[fake]), format="multipart")
    assert res.status_code == 400


def test_negative_price_rejected(api, fantasy):
    assert create(api, fantasy, price="-5").status_code == 400


def test_must_be_logged_in(fantasy):
    res = APIClient().post(URL, book_data(fantasy), format="multipart")
    assert res.status_code == 401


# ---------------------------------------------------------------- bundles


def test_create_bundle(api, fantasy):
    items = [
        {"title": "The Fellowship of the Ring", "author": "J.R.R. Tolkien"},
        {"title": "The Two Towers"},
        {"title": "The Return of the King"},
    ]
    res = create(api, fantasy, is_bundle=True, title="The Lord of the Rings", bundle_items=json.dumps(items))
    assert res.status_code == 201, res.data
    assert [b["title"] for b in res.data["bundle_items"]] == [i["title"] for i in items]
    assert res.data["book_count"] == 3


def test_bundle_needs_two_books(api, fantasy):
    res = create(api, fantasy, is_bundle=True, bundle_items=json.dumps([{"title": "Only one"}]))
    assert res.status_code == 400
    assert "bundle_items" in res.data
    assert create(api, fantasy, is_bundle=True).status_code == 400


def test_single_book_cannot_have_bundle_items(api, fantasy):
    res = create(api, fantasy, bundle_items=json.dumps(["A", "B"]))
    assert res.status_code == 400


# ---------------------------------------------------------------- libraries & sorting


def test_my_libraries_are_separate_and_private(api, fantasy, omer):
    create(api, fantasy, library="SELL", title="Sell me")
    create(api, fantasy, library="BUY", title="Want me")
    other = APIClient()
    other.force_authenticate(omer)
    create(other, fantasy, title="Omer's book")

    sell = api.get(URL, {"library": "SELL"}).data["results"]
    buy = api.get(URL, {"library": "BUY"}).data["results"]
    assert [b["title"] for b in sell] == ["Sell me"]
    assert [b["title"] for b in buy] == ["Want me"]


def test_sort_by_title_and_author(api, fantasy):
    create(api, fantasy, title="banana", author="Zed")
    create(api, fantasy, title="Apple", author="amy")
    create(api, fantasy, title="cherry", author="Bob")

    titles = [b["title"] for b in api.get(URL, {"library": "SELL", "ordering": "title"}).data["results"]]
    assert titles == ["Apple", "banana", "cherry"]  # case-insensitive A-Z

    authors = [b["author"] for b in api.get(URL, {"library": "SELL", "ordering": "author"}).data["results"]]
    assert authors == ["amy", "Bob", "Zed"]


def test_bad_query_params(api):
    assert api.get(URL, {"library": "X"}).status_code == 400
    assert api.get(URL, {"ordering": "price"}).status_code == 400


# ---------------------------------------------------------------- detail / edit / delete


def test_others_can_view_selling_and_wishlist_listings(api, fantasy, omer):
    sell_id = create(api, fantasy, library="SELL").data["id"]
    buy_id = create(api, fantasy, library="BUY").data["id"]
    other = APIClient()
    other.force_authenticate(omer)
    assert other.get(f"{URL}{sell_id}/").status_code == 200
    assert other.get(f"{URL}{buy_id}/").status_code == 200  # libraries are public


def test_owner_can_edit_and_delete(api, fantasy):
    lid = create(api, fantasy).data["id"]
    res = api.patch(f"{URL}{lid}/", {"price": "20.00", "details": "Price drop!"}, format="json")
    assert res.status_code == 200
    assert res.data["price"] == "20.00"
    assert api.delete(f"{URL}{lid}/").status_code == 204
    assert not Listing.objects.filter(id=lid).exists()


def test_cannot_move_listing_between_libraries(api, fantasy):
    lid = create(api, fantasy).data["id"]
    assert api.patch(f"{URL}{lid}/", {"library": "BUY"}, format="json").status_code == 400


def test_status_cannot_be_set_by_edit(api, fantasy):
    lid = create(api, fantasy).data["id"]
    api.patch(f"{URL}{lid}/", {"status": "SOLD"}, format="json")
    assert Listing.objects.get(id=lid).status == "ACTIVE"


def test_other_user_cannot_edit_or_delete(api, fantasy, omer):
    lid = create(api, fantasy).data["id"]
    other = APIClient()
    other.force_authenticate(omer)
    assert other.patch(f"{URL}{lid}/", {"price": "1"}, format="json").status_code == 403
    assert other.delete(f"{URL}{lid}/").status_code == 403


# ---------------------------------------------------------------- photos


def test_add_and_remove_photos_within_limits(api, fantasy):
    res = create(api, fantasy, n_photos=1)
    lid, first_photo = res.data["id"], res.data["photos"][0]["id"]

    # can't remove the last photo
    assert api.delete(f"{URL}{lid}/photos/{first_photo}/").status_code == 400

    added = api.post(f"{URL}{lid}/photos/", {"image": photo()}, format="multipart")
    assert added.status_code == 201
    assert api.delete(f"{URL}{lid}/photos/{first_photo}/").status_code == 204
    assert len(api.get(f"{URL}{lid}/").data["photos"]) == 1


def test_cannot_exceed_ten_photos(api, fantasy):
    lid = create(api, fantasy, n_photos=10).data["id"]
    res = api.post(f"{URL}{lid}/photos/", {"image": photo()}, format="multipart")
    assert res.status_code == 400


# ------------------------------------------------------------------ simple wishlist form + picked covers


def wishlist_data(genre, **overrides):
    data = {"library": "BUY", "title": "Dune", "author": "Frank Herbert", "language": "EN", "genres": [genre.id]}
    data.update(overrides)
    return data


def test_wishlist_needs_only_title_author_genres_language(api, fantasy):
    res = api.post(URL, wishlist_data(fantasy), format="multipart")
    assert res.status_code == 201, res.data
    assert res.data["price"] is None and res.data["condition"] == ""


def test_book_for_sale_still_needs_condition_and_price(api, fantasy):
    data = book_data(fantasy)
    data.pop("condition")
    data.pop("price")
    res = api.post(URL, data, format="multipart")
    assert res.status_code == 400
    assert "condition" in res.data and "price" in res.data


def test_wishlist_keeps_the_cover_the_user_picked(api, fantasy, monkeypatch):
    from books import covers

    monkeypatch.setattr(covers, "_search_cover_id", lambda p: 999)  # would be the automatic pick
    picked = "https://covers.openlibrary.org/b/id/123-L.jpg"
    res = api.post(URL, wishlist_data(fantasy, cover_url=picked), format="multipart")
    assert res.data["cover_url"] == picked
    # picking another one when editing
    other = "https://covers.openlibrary.org/b/id/456-L.jpg"
    assert api.patch(f"{URL}{res.data['id']}/", {"cover_url": other}, format="json").data["cover_url"] == other


def test_cover_must_come_from_open_library(api, fantasy):
    res = api.post(URL, wishlist_data(fantasy, cover_url="https://evil.example.com/x.jpg"), format="multipart")
    assert res.status_code == 400 and "cover_url" in res.data


def test_books_for_sale_dont_take_open_library_covers(api, fantasy):
    res = create(api, fantasy, cover_url="https://covers.openlibrary.org/b/id/1-L.jpg")
    assert res.status_code == 400 and "cover_url" in res.data
