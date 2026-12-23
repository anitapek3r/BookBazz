"""Blocking, reporting and moderation."""

import io
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from rest_framework.test import APIClient

from books import alerts
from books.models import Genre, Listing
from chat.models import TradeRequest
from safety import services
from safety.models import Block, Report
from safety.views import ReportThrottle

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


def test_report_keeps_what_it_looked_like(noa, dan):
    listing = book(dan, "Cheap iPhones")
    assert report(noa, "LISTING", listing.id, details="not a book").status_code == 201
    assert report(noa, "LISTING", listing.id).status_code == 201  # again: the same open report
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


def test_moderator_hides_a_listing(admin, noa, dan):
    listing = book(dan, "Bad ad")
    book(noa, "Bad ad", "BUY")
    report(noa, "LISTING", listing.id)
    assert admin.get("/admin/safety/report/").status_code == 200
    assert b"Bad ad" in admin.get(f"/admin/safety/report/{Report.objects.get().pk}/change/").content
    act(admin, "hide_listings")
    assert Report.objects.get().status == "ACTED"
    assert titles(noa) == [] and alerts.unseen_count(noa) == 0
    mine = api(dan)
    assert mine.get(f"/api/listings/{listing.id}/").data["status"] == "HIDDEN"
    assert mine.get("/api/profile/insights/").data["removed"] == 1  # the tab on Explore My Stats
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


def login(password="x-Strong-1"):
    return APIClient().post("/api/auth/login/", {"email": "dan@example.com", "password": password})


def test_a_suspended_account_is_logged_out_and_told_why(admin, noa, dan):
    tokens = login().data
    logged_in = APIClient(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    assert logged_in.get("/api/auth/me/").status_code == 200
    report(noa, "USER", dan.id)
    act(admin, "suspend_accounts")
    assert logged_in.get("/api/auth/me/").status_code == 401
    assert APIClient().post("/api/auth/refresh/", {"refresh": tokens["refresh"]}).status_code == 401
    assert login().status_code == 403 and "suspended" in str(login().data["detail"])
    assert login("a-wrong-guess").status_code == 401  # someone else isn't told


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


# --------------------------------------------------------------------------- limits and the demo


def test_reports_are_limited(noa, dan, monkeypatch):
    monkeypatch.setattr(ReportThrottle, "rate", "2/day")
    codes = [report(noa, "USER", dan.id).status_code for _ in range(3)]
    assert codes == [201, 201, 429]
    assert report(dan, "USER", noa.id).status_code == 201  # each reader has their own count


def test_the_demo_forgets_blocks_when_the_site_starts(dan):
    demo = User.objects.create_user(email="noa@demo.bookbazz.app", password="x", display_name="Noa", gender="F")
    services.block(demo, dan)
    services.block(dan, demo)
    call_command("seed_demo", stdout=io.StringIO())
    assert [b.blocker for b in Block.objects.all()] == [dan]  # a real reader's own block stays
