"""Blocking, reporting, moderation, rate limits and photo cleaning."""

import io
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from rest_framework.test import APIClient

from books import alerts
from books.models import Genre, Listing, ListingPhoto
from chat.models import TradeRequest
from config import images
from safety import services
from safety.models import Block, Report

User = get_user_model()
pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def make_user(name):
    return User.objects.create_user(email=f"{name}@example.com", password="x-Strong-1", display_name=name)


@pytest.fixture
def noa():
    return make_user("noa")


@pytest.fixture
def dan():
    return make_user("dan")


def api(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


def book(owner, title="Dune", library="SELL"):
    listing = Listing.objects.create(
        owner=owner,
        library=library,
        title=title,
        author="Frank Herbert",
        condition="GOOD",
        language="EN",
        price=Decimal("40"),
    )
    listing.genres.set(Genre.objects.filter(name="Science Fiction"))
    alerts.sync_listing(listing)
    return listing


def titles(user, path="/api/market/"):
    return [x["title"] for x in api(user).get(path).data["results"]]


def chat(buyer, listing):
    return api(buyer).post("/api/conversations/", {"listing_id": listing.id}).data["id"]


def photo_bytes(size=(60, 40), fmt="JPEG", **save):
    buffer = io.BytesIO()
    Image.new("RGB", size, "green").save(buffer, fmt, **save)
    return buffer.getvalue()


# --------------------------------------------------------------------------- blocking


@pytest.mark.parametrize("noa_blocks", [True, False])
def test_a_block_hides_both_from_each_other(noa, dan, noa_blocks):
    book(noa, "Emma")
    dans = book(dan, "Dune")
    book(noa, "Dune", "BUY")
    assert alerts.unseen_count(noa) == 1
    blocker, blocked = (noa, dan) if noa_blocks else (dan, noa)
    assert api(blocker).post("/api/blocks/", {"user_id": blocked.id}).status_code == 204
    assert "Dune" not in titles(noa) and "Emma" not in titles(dan)
    assert api(noa).get(f"/api/listings/{dans.id}/").status_code == 404
    assert titles(noa, f"/api/users/{dan.id}/listings/") == []
    assert alerts.unseen_count(noa) == 0
    assert api(noa).post("/api/conversations/", {"listing_id": dans.id}).status_code == 400
    # the blocker can still open the profile (to unblock); the blocked one can't
    assert api(blocker).get(f"/api/users/{blocked.id}/").data["blocked_by_me"] is True
    assert api(blocked).get(f"/api/users/{blocker.id}/").status_code == 404

    api(blocker).delete(f"/api/blocks/{blocked.id}/")
    assert "Dune" in titles(noa) and alerts.unseen_count(noa) == 1


def test_no_new_alert_across_a_block(noa, dan):
    services.block(noa, dan)
    book(noa, "Dune", "BUY")
    book(dan, "Dune")
    assert alerts.unseen_count(noa) == 0


def test_block_ends_the_chat_and_the_open_trade(noa, dan):
    cid = chat(dan, book(noa))
    api(dan).post(f"/api/conversations/{cid}/messages/", {"text": "hi"})
    trade = api(dan).post(f"/api/conversations/{cid}/trade/").data["id"]
    api(noa).post("/api/blocks/", {"user_id": dan.id})

    assert TradeRequest.objects.get(pk=trade).status == "CANCELLED"
    assert api(noa).get("/api/conversations/").data == []  # gone from my chats
    (theirs,) = api(dan).get("/api/conversations/").data
    assert theirs["can_message"] is False
    for user in (noa, dan):
        res = api(user).post(f"/api/conversations/{cid}/messages/", {"text": "hello?"})
        assert res.status_code == 400 and "block" not in str(res.data["detail"]).lower()
        assert api(user).post(f"/api/conversations/{cid}/trade/").status_code == 400


def test_block_list_and_not_myself(noa, dan):
    assert api(noa).post("/api/blocks/", {"user_id": noa.id}).status_code == 400
    for _ in range(2):  # twice is fine
        api(noa).post("/api/blocks/", {"user_id": dan.id})
    assert [b["display_name"] for b in api(noa).get("/api/blocks/").data] == ["dan"]
    assert api(dan).get("/api/blocks/").data == []
    api(dan).delete(f"/api/blocks/{dan.id}/")  # the blocked one can't lift it
    assert Block.objects.count() == 1


# --------------------------------------------------------------------------- reports


def report(user, kind, pk, **extra):
    return api(user).post("/api/reports/", {"kind": kind, "id": pk, "reason": "SCAM", **extra})


def test_report_keeps_what_it_looked_like(noa, dan, settings, django_capture_on_commit_callbacks):
    settings.MODERATION_EMAIL = "mod@example.com"
    listing = book(dan, "Cheap iPhones")
    with django_capture_on_commit_callbacks(execute=True):
        assert report(noa, "LISTING", listing.id, details="not a book").status_code == 201
        assert report(noa, "LISTING", listing.id).status_code == 201  # again: the same open report
    assert len(mail.outbox) == 1 and mail.outbox[0].to == ["mod@example.com"]
    dan.delete()
    (saved,) = Report.objects.all()
    assert saved.snapshot["title"] == "Cheap iPhones" and saved.snapshot["user"] == "dan"


def test_only_what_i_can_see_can_be_reported(noa, dan):
    stranger = make_user("stranger")
    cid = chat(dan, book(noa))
    message = api(dan).post(f"/api/conversations/{cid}/messages/", {"text": "send money first"}).data["id"]
    assert report(stranger, "MESSAGE", message).status_code == 400
    assert report(dan, "MESSAGE", message).status_code == 400  # my own
    assert report(noa, "MESSAGE", message).status_code == 201
    assert Report.objects.get().snapshot["text"] == "send money first"
    assert report(noa, "USER", noa.id).status_code == 400
    assert report(noa, "USER", dan.id).status_code == 201
    assert report(noa, "NONSENSE", 1).status_code == 400


# --------------------------------------------------------------------------- moderators


@pytest.fixture
def admin(client):
    client.force_login(User.objects.create_superuser(email="a@example.com", password="x", display_name="Admin"))
    return client


def act(admin, action):
    ids = list(Report.objects.values_list("pk", flat=True))
    return admin.post("/admin/safety/report/", {"action": action, "_selected_action": ids})


def test_moderator_hides_a_listing(admin, noa, dan, django_capture_on_commit_callbacks):
    listing = book(dan, "Bad ad")
    book(noa, "Bad ad", "BUY")
    report(noa, "LISTING", listing.id)
    assert admin.get("/admin/safety/report/").status_code == 200
    assert b"Bad ad" in admin.get(f"/admin/safety/report/{Report.objects.get().pk}/change/").content
    with django_capture_on_commit_callbacks(execute=True):
        act(admin, "hide_listings")
    assert Report.objects.get().status == "ACTED" and mail.outbox[-1].to == ["dan@example.com"]
    assert titles(noa) == [] and alerts.unseen_count(noa) == 0
    mine = api(dan)
    assert mine.get(f"/api/listings/{listing.id}/").data["status"] == "HIDDEN"
    assert mine.post(f"/api/listings/{listing.id}/reopen/").status_code == 400
    assert mine.post(f"/api/listings/{listing.id}/close/", {"final_price": 1}).status_code == 400
    assert mine.patch(f"/api/listings/{listing.id}/", {"title": "Good ad"}).status_code == 400
    assert mine.delete(f"/api/listings/{listing.id}/").status_code == 204


def test_moderator_suspends_an_account(admin, noa, dan):
    book(dan)
    cid = chat(noa, book(dan, "Emma"))
    report(noa, "USER", dan.id)
    act(admin, "suspend_accounts")
    dan.refresh_from_db()
    assert dan.is_active is False
    assert titles(noa) == [] and api(noa).get(f"/api/users/{dan.id}/").status_code == 404
    assert api(noa).post(f"/api/conversations/{cid}/messages/", {"text": "hi"}).status_code == 400


def test_staff_cannot_be_suspended_by_a_report(admin, noa):
    boss = User.objects.get(email="a@example.com")
    report(noa, "USER", boss.id)
    act(admin, "suspend_accounts")
    boss.refresh_from_db()
    assert boss.is_active and Report.objects.get().status == "OPEN"
    act(admin, "dismiss")
    assert Report.objects.get().status == "DISMISSED"


def test_readers_cannot_open_the_moderators_screen(client, noa):
    client.force_login(noa)
    assert client.get("/admin/safety/report/").status_code == 302


# --------------------------------------------------------------------------- rate limits


def test_messages_are_limited_but_reading_is_not(noa, dan):
    cid = chat(dan, book(noa))
    path = f"/api/conversations/{cid}/messages/"
    codes = [api(dan).post(path, {"text": "spam"}).status_code for _ in range(41)]
    assert codes[:40] == [201] * 40 and codes[40] == 429
    assert api(dan).get(path).status_code == 200
    assert api(noa).post(path, {"text": "stop"}).status_code == 201  # each account has its own count


# --------------------------------------------------------------------------- photos


def upload(user, content, name="a.jpg"):
    data = {
        "library": "SELL",
        "title": "T",
        "author": "A",
        "condition": "GOOD",
        "language": "EN",
        "price": "5",
        "genres": [Genre.objects.first().id],
        "uploaded_photos": [SimpleUploadedFile(name, content, content_type="image/jpeg")],
    }
    return api(user).post("/api/listings/", data, format="multipart")


def test_location_and_other_data_are_removed_from_photos(noa):
    exif = Image.Exif()
    exif[0x0112] = 6  # taken with the phone held upright
    exif[0x010F] = "SecretPhone"
    exif.get_ifd(0x8825)[1] = "N"
    exif.get_ifd(0x8825)[2] = (32.0, 47.0, 0.0)
    original = photo_bytes((60, 40), exif=exif, comment=b"home address")
    assert b"SecretPhone" in original and b"home address" in original
    assert upload(noa, original, "my home.jpg").status_code == 201

    photo = ListingPhoto.objects.get()
    assert "home" not in photo.image.name
    stored = photo.image.read()
    assert b"SecretPhone" not in stored and b"home address" not in stored
    with Image.open(io.BytesIO(stored)) as image:
        assert image.format == "JPEG" and not dict(image.getexif()) and image.size == (40, 60)  # turned upright


def test_only_real_photos(noa, monkeypatch):
    assert upload(noa, b"<script>alert(1)</script>").status_code == 400
    assert upload(noa, photo_bytes()[:300]).status_code == 400  # cut off in the middle
    assert upload(noa, photo_bytes(fmt="TIFF")).status_code == 400
    monkeypatch.setattr(images, "MAX_PIXELS", 1000)
    assert upload(noa, photo_bytes((60, 40))).status_code == 400  # a small file with far too many pixels
    assert not Listing.objects.exists()


def test_large_and_see_through_photos_are_converted(noa):
    buffer = io.BytesIO()
    Image.new("RGBA", (3000, 1500), (0, 0, 0, 0)).save(buffer, "PNG")
    assert upload(noa, buffer.getvalue(), "a.png").status_code == 201
    with Image.open(ListingPhoto.objects.get().image) as image:
        assert image.size == (2000, 1000) and image.getpixel((5, 5)) == (255, 255, 255)


def test_deleting_a_listing_deletes_its_files(noa, tmp_path, django_capture_on_commit_callbacks):
    pk = upload(noa, photo_bytes()).data["id"]
    assert list(tmp_path.rglob("*.jpg"))
    with django_capture_on_commit_callbacks(execute=True):
        api(noa).delete(f"/api/listings/{pk}/")
    assert not list(tmp_path.rglob("*.jpg"))
