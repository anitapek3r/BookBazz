"""Contact us (users/contact.py): the message arrives, and the owner's address never leaves the server."""

import pytest
from django.contrib.auth import get_user_model
from django.core import mail
from rest_framework.test import APIClient

OWNER = "owner@example.org"
LETTER = {"title": "A mistake", "message": "The price is wrong.\nLook at page 2.", "email": "dana@example.com"}

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def owner(settings):
    settings.CONTACT_EMAIL = OWNER


@pytest.fixture
def client():
    user = get_user_model().objects.create_user(email="dana@example.com", password="x", display_name="Dana")
    client = APIClient()
    client.force_authenticate(user)
    return client


def write(client, **changes):
    return client.post("/api/contact/", {**LETTER, **changes}, format="json")


def test_the_message_is_emailed_to_the_owner_who_can_press_reply(client):
    res = write(client)
    assert res.status_code == 204 and not res.content
    [email] = mail.outbox
    assert email.to == [OWNER] and email.reply_to == ["dana@example.com"]
    assert email.subject == "[BookBazz] A mistake"
    assert LETTER["message"] in email.body and "Dana" in email.body


@pytest.mark.parametrize(
    "changes",
    [{"title": " "}, {"message": ""}, {"email": "dana"}, {"email": ""}, {"title": "a" * 121}, {"message": "a" * 5001}],
)
def test_a_letter_with_something_missing_or_too_long_is_refused(client, changes):
    res = write(client, **changes)
    assert res.status_code == 400 and list(res.data) == list(changes)
    assert mail.outbox == []


def test_a_title_cannot_add_other_people_to_the_email(client):
    assert write(client, title="Hi\r\nBcc: victim@example.com").status_code == 204
    [email] = mail.outbox
    assert email.recipients() == [OWNER] and "\n" not in email.subject
    assert write(client, email="a@example.com\r\nBcc: victim@example.com").status_code == 400


def test_the_owners_address_is_never_in_an_answer(client, settings, monkeypatch):
    def fail(self, **_kwargs):
        raise OSError(f"mailbox {OWNER} is full")

    monkeypatch.setattr("django.core.mail.EmailMessage.send", fail)
    res = write(client)
    assert res.status_code == 503 and OWNER not in res.content.decode()

    settings.CONTACT_EMAIL = ""
    assert write(client).status_code == 503


def test_only_for_readers_who_are_logged_in():
    assert write(APIClient()).status_code == 401


def test_the_owners_inbox_is_not_flooded(client):
    assert [write(client).status_code for _ in range(6)] == [204] * 5 + [429]


def test_everyone_together_has_a_limit_too(client, monkeypatch):
    monkeypatch.setattr("users.views.AllContactThrottle.rate", "2/day")
    write(client)
    write(client)
    other = APIClient()
    other.force_authenticate(get_user_model().objects.create_user(email="b@example.com", password="x"))
    assert write(other).status_code == 429
