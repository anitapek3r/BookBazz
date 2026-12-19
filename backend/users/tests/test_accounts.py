"""Secure accounts: login limits, sessions, emails with links, deleting an account. Mostly what must NOT work."""

import io
import re

import pytest
from django.contrib.auth import get_user_model
from django.core import mail, signing
from PIL import Image
from rest_framework.test import APIClient

from books.models import Genre, Listing, ListingPhoto
from chat.models import Conversation, Message
from chat.services import post_message, start_conversation
from config.images import clean_photo
from users import tokens
from users.models import PickupCity

User = get_user_model()
PASSWORD = "Reading-is-fun-42"
NEW_PASSWORD = "Another-good-one-7"
AUTH = "/api/auth/"

pytestmark = pytest.mark.django_db


@pytest.fixture
def user():
    return User.objects.create_user(email="dana@example.com", password=PASSWORD, display_name="Dana")


@pytest.fixture
def do(django_capture_on_commit_callbacks):
    """do(path, data, token) -> response, with the emails really sent."""

    def request(path, data=None, token=None, method="post", **headers):
        client = APIClient()
        if token:
            client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        with django_capture_on_commit_callbacks(execute=True):
            return getattr(client, method)(AUTH + path, data or {}, format="json", **headers)

    return request


def login(do, password=PASSWORD, **headers):
    return do("login/", {"email": "dana@example.com", "password": password}, **headers)


def link_token():
    return re.search(r"#(\S+)", mail.outbox[-1].body).group(1)


# --------------------------------------------------------------------------- login limits


def test_wrong_passwords_are_limited_even_if_the_next_one_is_right(do, user):
    assert [login(do, "wrong").status_code for _ in range(5)] == [401] * 5
    res = login(do)
    assert res.status_code == 429 and "15 minutes" in res.data["detail"]


def test_a_correct_login_starts_the_count_again(do, user):
    for _ in range(3):
        for _ in range(4):
            login(do, "wrong")
        assert login(do).status_code == 200


def test_limit_is_the_same_for_unknown_emails(do):
    codes = [do("login/", {"email": "nobody@example.com", "password": "x"}).status_code for _ in range(6)]
    assert codes == [401] * 5 + [429]


def test_guessing_from_many_addresses_is_limited_per_account(do, user):
    codes = [login(do, "wrong", REMOTE_ADDR=f"10.0.0.{i}").status_code for i in range(26)]
    assert codes[:25] == [401] * 25 and codes[25] == 429


def test_a_made_up_forwarded_address_does_not_reset_the_limit(do, user):
    codes = [login(do, "wrong", HTTP_X_FORWARDED_FOR=f"1.2.3.{i}").status_code for i in range(6)]
    assert codes[5] == 429


def test_client_address_comes_from_the_hosts_header_when_set(do, user, settings):
    settings.CLIENT_IP_HEADER = "CF-Connecting-IP"
    for _ in range(6):
        res = login(do, "wrong", HTTP_CF_CONNECTING_IP="5.5.5.5")
    assert res.status_code == 429
    assert login(do, HTTP_CF_CONNECTING_IP="6.6.6.6").status_code == 200


# --------------------------------------------------------------------------- sessions


def test_refresh_token_works_once(do, user):
    first = login(do).data["refresh"]
    second = do("refresh/", {"refresh": first}).data
    assert second["refresh"] != first
    assert do("refresh/", {"refresh": first}).status_code == 401
    assert do("me/", token=second["access"], method="get").status_code == 200
    assert do("refresh/", {"refresh": second["refresh"]}).status_code == 200


def test_logout_ends_only_this_device(do, user):
    phone, laptop = login(do).data, login(do).data
    assert do("logout/", {"refresh": phone["refresh"]}).status_code == 204
    assert do("refresh/", {"refresh": phone["refresh"]}).status_code == 401
    assert do("refresh/", {"refresh": laptop["refresh"]}).status_code == 200
    assert do("logout/", {"refresh": "nonsense"}).status_code == 204


def test_logout_everywhere_ends_every_token_at_once(do, user):
    phone, laptop = login(do).data, login(do).data
    assert do("logout-all/", token=phone["access"]).status_code == 204
    for device in (phone, laptop):
        assert do("me/", token=device["access"], method="get").status_code == 401
        assert do("refresh/", {"refresh": device["refresh"]}).status_code == 401
    assert login(do).status_code == 200


def test_change_password(do, user):
    phone, laptop = login(do).data, login(do).data
    wrong = do("password/change/", {"current_password": "no", "password": NEW_PASSWORD}, phone["access"])
    assert wrong.status_code == 400
    weak = do("password/change/", {"current_password": PASSWORD, "password": "123"}, phone["access"])
    assert weak.status_code == 400
    res = do("password/change/", {"current_password": PASSWORD, "password": NEW_PASSWORD}, phone["access"])
    assert res.status_code == 200
    assert do("me/", token=laptop["access"], method="get").status_code == 401
    assert do("me/", token=res.data["access"], method="get").status_code == 200  # this device stays logged in
    assert mail.outbox[-1].to == ["dana@example.com"]
    assert login(do).status_code == 401 and login(do, NEW_PASSWORD).status_code == 200


def test_current_password_cannot_be_guessed_from_an_open_session(do, user):
    access = login(do).data["access"]
    for _ in range(5):
        do("password/change/", {"current_password": "no", "password": NEW_PASSWORD}, access)
    res = do("password/change/", {"current_password": PASSWORD, "password": NEW_PASSWORD}, access)
    assert res.status_code == 429


def test_refresh_token_of_a_deleted_or_suspended_account(do, user):
    refresh = login(do).data["refresh"]
    User.objects.filter(pk=user.pk).update(is_active=False)
    assert do("refresh/", {"refresh": refresh}).status_code == 401
    assert login(do).status_code == 403  # the owner learns it is suspended
    assert login(do, "wrong").status_code == 401  # anyone else doesn't
    user.delete()
    assert do("refresh/", {"refresh": refresh}).status_code == 401


# --------------------------------------------------------------------------- confirming an email


def test_signup_sends_a_link_that_confirms_the_address(do, settings):
    settings.REQUIRE_CONFIRMED_EMAIL = True
    settings.FRONTEND_URL = "https://books.example"
    data = {
        "email": "new@example.com",
        "display_name": "Win-a-prize.com",
        "gender": "F",
        "password": PASSWORD,
        "accept_terms": True,
    }
    res = do("register/", data)
    assert res.data["user"]["needs_email_confirmation"] is True
    message = mail.outbox[-1]
    assert message.to == ["new@example.com"] and "https://books.example/confirm-email#" in message.body
    assert "Win-a-prize" not in message.body + message.alternatives[0].content  # no words of the person signing up

    assert do("email/confirm/", {"token": link_token()[:-2] + "xx"}).status_code == 400
    assert do("email/confirm/", {"token": link_token()}).data == {"changed": False}
    assert do("email/confirm/", {"token": link_token()}).status_code == 200  # opening it twice is fine
    assert do("me/", token=res.data["access"], method="get").data["needs_email_confirmation"] is False


def test_unconfirmed_accounts_can_look_but_not_write(user, settings):
    settings.REQUIRE_CONFIRMED_EMAIL = True
    client = APIClient()
    client.force_authenticate(user)
    assert client.get("/api/market/").status_code == 200
    for path in ("/api/listings/", "/api/conversations/"):
        res = client.post(path, {})
        assert res.status_code == 403 and "Confirm your email" in res.data["detail"]
    User.objects.filter(pk=user.pk).update(email_confirmed_at="2026-01-01T00:00Z")
    client.force_authenticate(User.objects.get(pk=user.pk))
    assert client.post("/api/listings/", {}).status_code == 400


def test_emails_are_in_the_readers_language(do):
    data = {"email": "he@example.com", "display_name": "N", "gender": "F", "password": PASSWORD, "accept_terms": True}
    do("register/", data, HTTP_ACCEPT_LANGUAGE="he")
    do("password/forgot/", {"email": "he@example.com"}, HTTP_ACCEPT_LANGUAGE="en")
    assert "סיסמה" in mail.outbox[-1].subject and 'dir="rtl"' in mail.outbox[-1].alternatives[0].content


# --------------------------------------------------------------------------- forgotten password


def test_forgot_password_never_tells_whether_an_account_exists(do, user):
    known, unknown = (do("password/forgot/", {"email": e}) for e in ("dana@example.com", "nobody@example.com"))
    assert (known.status_code, known.data) == (unknown.status_code, unknown.data) == (204, None)
    assert [m.to for m in mail.outbox] == [["dana@example.com"]]


def test_forgot_password_cannot_flood_an_inbox(do, user):
    codes = [
        do("password/forgot/", {"email": "dana@example.com"}, REMOTE_ADDR=f"10.0.0.{i}").status_code for i in range(4)
    ]
    assert codes == [204, 204, 204, 429] and len(mail.outbox) == 3


def test_reset_password_link_works_once_and_ends_sessions(do, user):
    old_session = login(do).data
    do("password/forgot/", {"email": "dana@example.com"})
    token = link_token()
    assert do("password/reset/", {"token": token, "password": "123"}).status_code == 400
    assert do("password/reset/", {"token": token, "password": NEW_PASSWORD}).status_code == 204
    assert do("password/reset/", {"token": token, "password": PASSWORD}).status_code == 400
    assert do("me/", token=old_session["access"], method="get").status_code == 401
    assert login(do, NEW_PASSWORD).status_code == 200


def test_reset_links_expire_and_are_not_interchangeable(do, user, monkeypatch):
    confirm = tokens.make_link_token(tokens.CONFIRM_EMAIL, user)
    assert do("password/reset/", {"token": confirm, "password": NEW_PASSWORD}).status_code == 400
    real = signing.time.time
    token = tokens.make_link_token(tokens.RESET_PASSWORD, user)
    monkeypatch.setattr(signing.time, "time", lambda: real() + 3601)
    assert do("password/reset/", {"token": token, "password": NEW_PASSWORD}).status_code == 400


def test_without_an_email_service_the_site_says_so(do, user, settings):
    settings.EMAIL_AVAILABLE = False
    assert do("password/forgot/", {"email": "dana@example.com"}).status_code == 403


# --------------------------------------------------------------------------- changing the email


def test_new_email_counts_only_after_its_link_is_opened(do, user):
    access = login(do).data["access"]
    assert do("email/change/", {"email": "d2@example.com", "password": "no"}, access).status_code == 400
    assert do("email/change/", {"email": "d2@example.com", "password": PASSWORD}, access).status_code == 204
    user.refresh_from_db()
    assert user.email == "dana@example.com" and mail.outbox[-1].to == ["d2@example.com"]
    token = link_token()
    assert do("email/confirm/", {"token": token}).data == {"changed": True}
    user.refresh_from_db()
    assert user.email == "d2@example.com" and mail.outbox[-1].to == ["dana@example.com"]  # the old inbox is told
    assert do("me/", token=access, method="get").status_code == 401
    assert do("email/confirm/", {"token": token}).status_code == 400


def test_new_email_must_be_free(do, user):
    User.objects.create_user(email="taken@example.com", password=PASSWORD, display_name="T")
    access = login(do).data["access"]
    res = do("email/change/", {"email": "Taken@example.com", "password": PASSWORD}, access)
    assert res.status_code == 400 and "email" in res.data


# --------------------------------------------------------------------------- the shared demo account


def test_visitors_cannot_take_over_the_demo_account(do, settings):
    settings.DEMO_MODE = True
    settings.DEMO_LOGIN_EMAIL = "noa@demo.bookbazz.app"
    User.objects.create_user(email="noa@demo.bookbazz.app", password="bookbazz-demo", display_name="Noa")
    access = do("demo/").data["access"]
    secret = {"password": "bookbazz-demo", "current_password": "bookbazz-demo", "email": "me@example.com"}
    for path in ("password/change/", "email/change/", "account/delete/", "logout-all/"):
        assert do(path, secret, access).status_code == 403, path


# --------------------------------------------------------------------------- deleting and downloading


@pytest.fixture
def chat_with_omer(user, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    omer = User.objects.create_user(email="omer@example.com", password=PASSWORD, display_name="Omer")
    book = Listing.objects.create(
        owner=user, library="SELL", title="Dune", author="Frank Herbert", condition="GOOD", language="EN", price=40
    )
    book.genres.set(Genre.objects.all()[:1])
    buffer = io.BytesIO()
    Image.new("RGB", (8, 8)).save(buffer, "PNG")
    ListingPhoto.objects.create(listing=book, image=clean_photo(buffer))
    PickupCity.objects.create(user=user, name="Haifa", latitude=32, longitude=35)
    conversation, _ = start_conversation(omer, book)
    post_message(conversation, omer, text="Is it free?")
    post_message(conversation, user, text="My phone is 050-0000000")
    return omer, conversation


def test_delete_account_erases_everything_of_mine(do, user, chat_with_omer, tmp_path):
    omer, _conversation = chat_with_omer
    access = login(do).data["access"]
    assert len(list(tmp_path.rglob("*.jpg"))) == 1
    assert do("account/delete/", {"password": "no"}, access).status_code == 400
    assert do("account/delete/", {"password": PASSWORD}, access).status_code == 204
    assert not User.objects.filter(pk=user.pk).exists() and not Listing.objects.exists()
    assert list(tmp_path.rglob("*.jpg")) == []
    assert do("me/", token=access, method="get").status_code == 401

    client = APIClient()
    client.force_authenticate(omer)
    (chat,) = client.get("/api/conversations/").data
    assert chat["other_user"] is None and chat["can_message"] is False
    messages = client.get(f"/api/conversations/{chat['id']}/messages/").data["results"]
    assert [m["text"] for m in messages] == ["Is it free?"]
    assert client.post(f"/api/conversations/{chat['id']}/messages/", {"text": "hello?"}).status_code == 400
    assert Message.objects.count() == 1


def test_a_chat_nobody_is_in_is_deleted(do, user, chat_with_omer):
    omer, _conversation = chat_with_omer
    do("account/delete/", {"password": PASSWORD}, login(do).data["access"])
    omer_access = do("login/", {"email": omer.email, "password": PASSWORD}).data["access"]
    do("account/delete/", {"password": PASSWORD}, omer_access)
    assert not Conversation.objects.exists() and not Message.objects.exists()


def test_download_my_data_has_only_my_side(do, user, chat_with_omer):
    data = do("account/export/", token=login(do).data["access"], method="get").json()
    assert data["account"]["email"] == "dana@example.com"
    assert [x["title"] for x in data["listings"]] == ["Dune"] and data["pickup_cities"][0]["name"] == "Haifa"
    assert [m["text"] for m in data["messages_sent"]] == ["My phone is 050-0000000"]
    assert "omer@example.com" not in str(data) and "password" not in str(data).lower()


# --------------------------------------------------------------------------- terms of use and privacy policy


def test_signing_up_needs_the_terms(do, db, settings):
    data = {"email": "new@example.com", "display_name": "Noa", "gender": "F", "password": PASSWORD}
    for refused in ({}, {"accept_terms": False}):
        res = do("register/", data | refused)
        assert res.status_code == 400 and "accept_terms" in res.data
    assert not User.objects.exists()
    res = do("register/", data | {"accept_terms": True})
    assert res.data["user"]["needs_terms"] is False
    user = User.objects.get()
    assert user.terms_version == settings.TERMS_VERSION and user.terms_accepted_at is not None


def test_changed_terms_are_accepted_once_more(do, user, settings):
    access = login(do).data["access"]  # an account from before the terms
    assert do("me/", token=access, method="get").data["needs_terms"] is True
    assert do("terms/", {"accept_terms": False}, access).status_code == 400
    assert do("terms/", {"accept_terms": True}, access).data["needs_terms"] is False
    settings.TERMS_VERSION = "2030-01-01"
    assert do("me/", token=access, method="get").data["needs_terms"] is True
    assert do("terms/", {"accept_terms": True}).status_code == 401


def test_nobody_is_asked_for_the_shared_demo_account(db, settings):
    assert User(email=f"noa@{settings.DEMO_EMAIL_DOMAIN}").needs_terms is False


def test_the_website_shows_the_same_version(settings):
    page = settings.BASE_DIR.parent / "frontend" / "src" / "legal" / "index.js"
    assert f'TERMS_VERSION = "{settings.TERMS_VERSION}"' in page.read_text(encoding="utf-8")
