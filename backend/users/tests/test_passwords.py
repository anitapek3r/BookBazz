"""Forgot password (users/passwords.py): the emailed link, and what a new password ends. Mostly what must NOT work."""

import re
from datetime import datetime, timedelta

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import PasswordResetTokenGenerator
from django.core import mail
from rest_framework.test import APIClient

from users import passwords

User = get_user_model()
OLD = "Reading-is-fun-42"
NEW = "Another-good-one-7"
AUTH = "/api/auth/"

pytestmark = pytest.mark.django_db


@pytest.fixture
def user():
    return User.objects.create_user(email="dana@example.com", password=OLD, display_name="Dana")


def post(path, data, **headers):
    return APIClient().post(AUTH + path, data, format="json", **headers)


def forgot(email="dana@example.com", **headers):
    return post("password/forgot/", {"email": email}, **headers)


def reset(key, password=NEW):
    return post("password/reset/", {"key": key, "password": password})


def login(password):
    return post("login/", {"email": "dana@example.com", "password": password})


def emailed_key():
    return re.search(r"/reset-password#(\S+)", mail.outbox[-1].body).group(1)


def test_the_emailed_link_sets_a_new_password(user, settings):
    settings.FRONTEND_URL = "https://books.example"
    assert forgot("  Dana@Example.com ").status_code == 204
    [message] = mail.outbox
    assert message.to == ["dana@example.com"] and "https://books.example/reset-password#" in message.body
    html = message.alternatives[0].content
    assert f'href="https://books.example/reset-password#{emailed_key()}"' in html

    assert reset(emailed_key()).status_code == 204
    assert login(OLD).status_code == 401 and login(NEW).status_code == 200


def test_the_link_works_only_once_even_for_the_same_password(user):
    forgot()
    key = emailed_key()
    assert reset(key, OLD).status_code == 204
    res = reset(key)
    assert res.status_code == 400 and "doesn't work any more" in res.data["detail"][0]
    assert login(OLD).status_code == 200


def test_an_older_link_dies_with_the_new_password(user):
    forgot()
    older = emailed_key()
    forgot()
    assert reset(emailed_key()).status_code == 204
    assert reset(older, "Third-password-9").status_code == 400


@pytest.mark.parametrize(("minutes", "status"), [(59, 204), (61, 400)])
def test_the_link_works_for_an_hour(user, monkeypatch, minutes, status):
    key = passwords.make_link(user).split("#")[1]
    later = datetime.now() + timedelta(minutes=minutes)
    monkeypatch.setattr(PasswordResetTokenGenerator, "_now", lambda self: later)
    assert reset(key).status_code == status


@pytest.mark.parametrize("key", ["", "1", "1.", ".abc", "x.y", "²." + "a" * 8, "9" * 40 + ".abc", "1.abc-def"])
def test_made_up_links_are_refused(user, key):
    assert reset(key).status_code == 400
    assert login(OLD).status_code == 200


def test_a_link_opens_only_its_own_account(user):
    other = User.objects.create_user(email="ben@example.com", password=OLD, display_name="Ben")
    token = passwords.make_link(user).split(".")[-1]
    assert reset(f"{other.pk}.{token}").status_code == 400


def test_a_space_copied_along_with_the_new_password_does_not_lock_you_out(user):
    """Signing up and logging in drop spaces around the password, so choosing a new one must too."""
    forgot()
    assert reset(emailed_key(), f" {NEW} ").status_code == 204
    assert login(NEW).status_code == 200
    assert login(f"{NEW} ").status_code == 200


def test_a_weak_password_is_refused_and_the_link_still_works(user):
    forgot()
    res = reset(emailed_key(), "123")
    assert res.status_code == 400 and "password" in res.data
    assert reset(emailed_key()).status_code == 204


def test_the_answer_never_tells_whether_an_account_exists(user):
    known, unknown = forgot(), forgot("nobody@example.com")
    assert (known.status_code, known.data) == (unknown.status_code, unknown.data) == (204, None)
    assert len(mail.outbox) == 1


def test_no_email_for_demo_readers_or_suspended_accounts(user, settings):
    User.objects.create_user(email="noa@demo.bookbazz.app", password=OLD, display_name="Noa")
    assert forgot("noa@demo.bookbazz.app").status_code == 204
    settings.DEMO_LOGIN_EMAIL = "dana@example.com"
    assert forgot().status_code == 204
    settings.DEMO_LOGIN_EMAIL = ""
    link = passwords.make_link(user).split("#")[1]
    user.is_active = False
    user.save()
    assert forgot().status_code == 204
    assert reset(link).status_code == 400
    assert mail.outbox == []


def test_an_inbox_cannot_be_flooded(user):
    # from a different address every time, and written differently
    emails = ["dana@example.com", "DANA@example.com", " dana@example.com", "dana@example.com"]
    codes = [forgot(e, REMOTE_ADDR=f"10.0.0.{i}").status_code for i, e in enumerate(emails)]
    assert codes == [204, 204, 204, 429]
    assert len(mail.outbox) == 3
    assert forgot("nobody@example.com").status_code == 204  # someone else isn't held up


def test_one_address_cannot_ask_forever(user):
    codes = [forgot(f"reader{i}@example.com").status_code for i in range(21)]
    assert codes == [204] * 20 + [429]


def test_without_an_email_service_the_site_says_so(user, settings):
    settings.EMAIL_AVAILABLE = False
    res = forgot()
    assert res.status_code == 503 and "can't send emails" in res.data["detail"]


def test_a_mail_server_that_fails_does_not_break_the_page(user, monkeypatch, caplog):
    def fail(self, *args, **kwargs):
        raise OSError("no connection")

    monkeypatch.setattr("django.core.mail.EmailMultiAlternatives.send", fail)
    assert forgot().status_code == 204
    assert "could not be sent" in caplog.text


def test_the_link_is_never_logged_on_the_live_site(user, settings, caplog):
    settings.SHOW_EMAIL_LINKS = False
    forgot()
    assert "reset-password" not in caplog.text
    settings.SHOW_EMAIL_LINKS = True  # on a developer's computer
    forgot()
    assert emailed_key() in caplog.text


def test_the_email_is_in_the_language_of_the_page(user):
    forgot(HTTP_ACCEPT_LANGUAGE="he")
    [message] = mail.outbox
    assert message.subject == "בחירת סיסמה חדשה ל־BookBazz"
    assert 'dir="rtl"' in message.alternatives[0].content


def me(token):
    return APIClient().get(AUTH + "me/", HTTP_AUTHORIZATION=f"Bearer {token}").status_code


def test_a_new_password_logs_out_every_device(user):
    before = login(OLD).data
    assert me(before["access"]) == 200
    assert post("refresh/", {"refresh": before["refresh"]}).status_code == 200

    forgot()
    reset(emailed_key())
    assert me(before["access"]) == 401
    assert post("refresh/", {"refresh": before["refresh"]}).status_code == 401

    after = login(NEW).data
    renewed = post("refresh/", {"refresh": after["refresh"]})
    assert renewed.status_code == 200 and me(renewed.data["access"]) == 200


def test_the_login_of_a_deleted_account_is_refused(user):
    refresh = login(OLD).data["refresh"]
    user.delete()
    assert post("refresh/", {"refresh": refresh}).status_code == 401
