"""The Settings page: name, password and deleting the account (users/accounts.py)."""

import io

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from rest_framework.test import APIClient

from books.models import Listing
from chat import trades
from chat.models import Conversation, Message, TradeRequest
from chat.services import post_message, start_conversation
from users.pictures import set_picture

User = get_user_model()
OLD = "Reading-is-fun-42"
NEW = "Another-good-one-7"

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


def make(name, email=None, **more):
    return User.objects.create_user(
        email=email or f"{name.lower()}@example.com", password=OLD, display_name=name, gender="F", **more
    )


@pytest.fixture
def dana():
    return make("Dana")


def login(user, password=OLD):
    """A client that is logged in like a browser, with real tokens; None if the login is refused."""
    client = APIClient()
    res = client.post("/api/auth/login/", {"email": user.email, "password": password}, format="json")
    if res.status_code != 200:
        return None
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {res.data['access']}")
    return client


def change(client, current=OLD, password=NEW):
    return client.post("/api/auth/password/change/", {"current_password": current, "password": password}, format="json")


def delete(client, current=OLD):
    return client.post("/api/auth/me/delete/", {"current_password": current}, format="json")


def photo():
    out = io.BytesIO()
    Image.new("RGB", (20, 20), "red").save(out, "PNG")
    return SimpleUploadedFile("p.png", out.getvalue(), content_type="image/png")


def book(owner, title="Dune", library="SELL"):
    price = 30 if library == "SELL" else None
    return Listing.objects.create(owner=owner, library=library, title=title, author="F", language="EN", price=price)


def test_changing_the_name(dana):
    client = login(dana)
    res = client.patch("/api/auth/me/", {"display_name": "  Dana B  "}, format="json")
    assert res.status_code == 200 and res.data["display_name"] == "Dana B"
    assert client.patch("/api/auth/me/", {"display_name": "   "}, format="json").status_code == 400
    assert client.patch("/api/auth/me/", {"display_name": "x" * 51}, format="json").status_code == 400


def test_a_new_password_keeps_this_device_and_logs_out_the_others(dana):
    here, elsewhere = login(dana), login(dana)
    res = change(here)
    assert res.status_code == 200
    assert elsewhere.get("/api/auth/me/").status_code == 401
    here.credentials(HTTP_AUTHORIZATION=f"Bearer {res.data['access']}")
    assert here.get("/api/auth/me/").status_code == 200
    again = here.post("/api/auth/refresh/", {"refresh": res.data["refresh"]}, format="json")
    assert again.status_code == 200
    assert login(dana, OLD) is None and login(dana, NEW)


def test_the_current_password_is_needed(dana):
    client = login(dana)
    res = change(client, current="wrong")
    assert res.status_code == 400 and "current password" in str(res.data["detail"])
    assert delete(client, current="wrong").status_code == 400
    assert delete(client, current="").status_code == 400
    assert login(dana) and User.objects.filter(pk=dana.pk).exists()
    assert change(APIClient()).status_code == 401 and delete(APIClient()).status_code == 401


def test_a_weak_new_password_is_refused(dana):
    res = change(login(dana), password="123")
    assert res.status_code == 400 and "password" in res.data
    assert login(dana)


def test_the_current_password_cannot_be_guessed_forever(dana):
    client = login(dana)
    answers = [change(client, current=f"guess-{i}").status_code for i in range(11)]
    assert answers == [400] * 10 + [429]
    assert delete(client).status_code == 429  # one limit for both


def test_the_shared_demo_account_is_protected():
    noa = make("Noa", "noa@demo.bookbazz.app")
    client = login(noa)
    assert client.get("/api/auth/me/").data["is_demo"] is True
    assert client.patch("/api/auth/me/", {"display_name": "Rude"}, format="json").status_code == 403
    assert change(client).status_code == 403 and delete(client).status_code == 403
    assert client.patch("/api/auth/me/", {"gender": "M"}, format="json").status_code == 200
    noa.refresh_from_db()
    assert noa.display_name == "Noa" and noa.check_password(OLD)


def test_moderators_are_not_deleted_from_the_site():
    boss = make("Boss", is_staff=True)
    assert delete(login(boss)).status_code == 403
    assert User.objects.filter(pk=boss.pk).exists()


def test_deleting_the_account_erases_everything_it_wrote(dana, media, django_capture_on_commit_callbacks):
    ben = make("Ben")
    mine, theirs = book(dana), book(ben, "Emma")
    mine.photos.create(image=photo())
    book(dana, "Emma", library="BUY")
    set_picture(dana, photo())
    chat, _created = start_conversation(ben, mine)
    post_message(chat, ben, text="Hello, is it still for sale?")
    post_message(chat, dana, text="Yes")
    post_message(chat, dana, kind=Message.Kind.IMAGE, image=photo())
    post_message(chat, ben, kind=Message.Kind.IMAGE, image=photo())
    trades.start_trade(chat, ben)
    assert len([p for p in media.rglob("*") if p.is_file()]) == 4

    client = login(dana)
    with django_capture_on_commit_callbacks(execute=True):
        assert delete(client).status_code == 204

    assert not User.objects.filter(pk=dana.pk).exists()
    assert list(Listing.objects.all()) == [theirs]
    assert not TradeRequest.objects.exists()
    assert len([p for p in media.rglob("*") if p.is_file()]) == 1  # only Ben's own photo is left
    assert client.get("/api/auth/me/").status_code == 401 and login(dana) is None

    other = login(ben)  # keeps the chat with their own two messages, and can't write to nobody
    [shown] = other.get("/api/conversations/").data
    assert shown["other_user"] is None and shown["can_message"] is False
    messages = other.get(f"/api/conversations/{chat.pk}/messages/").data["results"]
    assert [m["sender"]["display_name"] for m in messages] == ["Ben", "Ben"]
    assert other.post(f"/api/conversations/{chat.pk}/messages/", {"text": "?"}, format="json").status_code == 400


def test_a_chat_ends_when_both_sides_are_gone(dana):
    ben = make("Ben")
    chat, _created = start_conversation(ben, book(dana))
    post_message(chat, ben, text="Hello")
    assert delete(login(dana)).status_code == 204
    assert Conversation.objects.count() == 1
    assert delete(login(ben)).status_code == 204
    assert Conversation.objects.count() == 0


def test_no_empty_chat_is_left_when_only_the_deleted_reader_wrote(dana):
    ben = make("Ben")
    chat, _created = start_conversation(dana, book(ben))
    post_message(chat, dana, text="Hello")
    assert delete(login(dana)).status_code == 204
    assert Conversation.objects.count() == 0
