"""
Photo of a shelf (docs/spiral/turn-1.md): R1-R10 are the rules of the specification. The AI is faked, so these tests
check what we send and how we handle an answer, not how well the AI reads.
"""

# ruff: noqa: F811 (pytest fixtures imported from test_helpers)

import base64
import io
import urllib.error

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from books.models import Listing

from .test_helpers import ai_key, json_reply, no_ai, photo, post_with, reader  # noqa: F401 (fixtures)

URL = "/api/ai/read-shelf/"
HOBBIT = {"title": "The Hobbit", "author": "J.R.R. Tolkien", "language": "EN"}
SAPIENS = {"title": "קיצור תולדות האנושות", "author": "יובל נח הררי", "language": "HE"}


def read(reply, user, image=None):
    return post_with([reply], user, URL, {"image": image or photo()}, format="multipart")


def answer(*books):
    return json_reply({"books": list(books)})


def test_the_books_are_listed_in_order(ai_key, reader):
    res, _ = read(answer(SAPIENS, HOBBIT), reader)
    assert res.status_code == 200
    assert res.data == {"books": [{**SAPIENS, "owned": False}, {**HOBBIT, "owned": False}]}


def test_r1_needs_login(client):
    assert client.post(URL).status_code == 401


def test_r2_a_missing_or_too_big_photo_is_refused(ai_key, reader):
    res, fake = post_with([], reader, URL, {}, format="multipart")
    assert res.status_code == 400 and not fake.requests
    big = SimpleUploadedFile("big.jpg", b"x" * (10 * 1024 * 1024 + 1), content_type="image/jpeg")
    res, fake = post_with([], reader, URL, {"image": big}, format="multipart")
    assert res.status_code == 400 and "10 MB" in res.data["detail"] and not fake.requests


def test_r2_a_file_that_is_not_a_picture_is_refused(ai_key, reader):
    bad = SimpleUploadedFile("x.png", b"not an image", content_type="image/png")
    res, fake = post_with([], reader, URL, {"image": bad}, format="multipart")
    assert res.status_code == 422 and not fake.requests


def test_r2_a_picture_with_too_many_pixels_is_refused(ai_key, reader, monkeypatch):
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 1000)  # Pillow stops at twice this
    res, fake = post_with([], reader, URL, {"image": photo()}, format="multipart")
    assert res.status_code == 422 and not fake.requests


def test_r3_nothing_is_saved(ai_key, reader, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    read(answer(HOBBIT), reader)
    assert not Listing.objects.exists()
    assert not list(tmp_path.iterdir())


def test_r4_the_photo_is_made_smaller(ai_key, reader):
    _, fake = read(answer(HOBBIT), reader, photo((4000, 3000)))
    picture = fake.requests[0]["contents"][0]["parts"][0]["inlineData"]
    assert picture["mimeType"] == "image/jpeg"
    assert Image.open(io.BytesIO(base64.b64decode(picture["data"]))).size == (2048, 1536)


def test_r5_at_most_40_books(ai_key, reader):
    res, _ = read(answer(*({**HOBBIT, "title": f"Book {i}"} for i in range(45))), reader)
    assert [b["title"] for b in res.data["books"]] == [f"Book {i}" for i in range(40)]


def test_r6_the_answer_is_checked(ai_key, reader):
    res, _ = read(
        answer(
            {"title": "  ", "author": "Nobody", "language": "EN"},  # no title: dropped
            HOBBIT,
            {"title": "THE HOBBIT", "author": "JRR Tolkien", "language": "EN"},  # the same book again: dropped
            {"title": "The Hobbit", "author": "Another Author", "language": "EN"},  # another book: kept
            {"title": "T" * 300, "author": None, "language": "KLINGON"},  # cut; no author; no such language
            {"title": "Long", "author": "A" * 300, "language": "EN"},  # as long as a listing's author can be
            "not a book",
        ),
        reader,
    )
    assert [{k: v for k, v in book.items() if k != "owned"} for book in res.data["books"]] == [
        HOBBIT,
        {"title": "The Hobbit", "author": "Another Author", "language": "EN"},
        {"title": "T" * 200, "author": "", "language": ""},
        {"title": "Long", "author": "A" * 120, "language": "EN"},
    ]


def test_r7_the_ai_is_told_not_to_guess(ai_key, reader):
    _, fake = read(answer(HOBBIT), reader)
    assert "Never guess" in fake.requests[0]["contents"][0]["parts"][1]["text"]


@pytest.mark.parametrize("reply", [{"books": []}, {"books": None}, {"books": [{"title": "", "author": ""}]}])
def test_r8_no_readable_book(ai_key, reader, reply):
    res, _ = read(json_reply(reply), reader)
    assert res.status_code == 422 and "No books could be read" in res.data["detail"]


def test_r9_without_ai(no_ai, reader):
    res, _ = post_with([], reader, URL, {"image": photo()}, format="multipart")
    assert res.status_code == 503


@pytest.mark.parametrize(
    "reply",
    [
        urllib.error.HTTPError("u", 429, "Too many", {}, None),
        urllib.error.URLError("down"),
        {"role": "model", "parts": [{"text": '{"books": [{"title": "The Ho'}]},  # cut off in the middle
    ],
)
def test_r9_when_the_ai_fails(ai_key, reader, reply):
    res, _ = read(reply, reader)
    assert res.status_code == 503


def test_r10_three_photos_a_minute(ai_key, reader, django_user_model):
    for _ in range(3):
        assert read(answer(HOBBIT), reader)[0].status_code == 200
    res, fake = read(answer(HOBBIT), reader)
    assert res.status_code == 429 and not fake.requests
    assert res.data["detail"] == "You've reached the limit for shelf photos. Try again later."
    other = django_user_model.objects.create_user(email="other@example.com", password="x-Strong-pass-1")
    assert read(answer(HOBBIT), other)[0].status_code == 200  # each user has their own limit


def test_r10_twenty_photos_a_day(ai_key, reader, monkeypatch):
    from ai import views

    monkeypatch.setattr(views.ShelfMinuteThrottle, "rate", "100/min")
    codes = [read(answer(HOBBIT), reader)[0].status_code for _ in range(21)]
    assert codes == [200] * 20 + [429]


def test_r11_messages_in_hebrew(ai_key, reader):
    res, _ = post_with([answer()], reader, URL, {"image": photo()}, format="multipart", HTTP_ACCEPT_LANGUAGE="he")
    assert "לא הצלחנו לקרוא ספרים" in res.data["detail"]


# ------------------------------------------------------------------ turn 2 (docs/spiral/turn-2.md)


def test_r21_a_book_the_reader_already_has_is_marked(ai_key, reader):
    Listing.objects.create(owner=reader, library="SELL", status="DRAFT", **HOBBIT)
    res, _ = read(answer(HOBBIT, SAPIENS), reader)
    assert [b["owned"] for b in res.data["books"]] == [True, False]


def test_r23_the_ai_is_asked_for_normal_capital_letters(ai_key, reader):
    _, fake = read(answer(HOBBIT), reader)
    assert "normal capital letters" in fake.requests[0]["contents"][0]["parts"][1]["text"]
