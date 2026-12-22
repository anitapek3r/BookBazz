"""
Bazz's other AI helpers: reading a cover photo, and the chat box (questions about the site, books described in
plain words). Gemini is faked (FakeGemini from test_agent): we check what is sent, how the answer is checked, and what
happens without AI.
"""

import base64
import io
import json
import urllib.error
from unittest import mock

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from ai import market_query
from books.models import Genre, Listing

from .test_agent import FakeGemini, client_for

COVER_URL = "/api/ai/read-cover/"
ASK_URL = "/api/agent/ask/"


@pytest.fixture
def ai_key(settings):
    settings.GEMINI_API_KEY = "test-key"
    settings.GEMINI_MODEL = "gemini-test"


@pytest.fixture
def no_ai(settings):
    settings.GEMINI_API_KEY = ""


@pytest.fixture
def reader(django_user_model):
    return django_user_model.objects.create_user(
        email="reader@example.com", password="x-Strong-pass-1", display_name="Rina", gender="F"
    )


def json_reply(data):
    return {"role": "model", "parts": [{"text": json.dumps(data)}]}


def text_reply(text):
    return json_reply({"kind": "question", "answer": text})


def photo(size=(2400, 1600)):
    out = io.BytesIO()
    Image.new("RGB", size, "orange").save(out, "PNG")
    return SimpleUploadedFile("cover.png", out.getvalue(), content_type="image/png")


def post_with(replies, user, url, data, **kwargs):
    fake = FakeGemini(replies)
    with mock.patch("ai.gemini.urllib.request.urlopen", fake):
        res = client_for(user).post(url, data, **kwargs)
    return res, fake


# ------------------------------------------------------------------ read the cover


def test_read_cover_fills_the_form(ai_key, reader):
    reply = json_reply(
        {
            "found": True,
            "title": "The Hobbit",
            "series": "",
            "author": "J.R.R. Tolkien",
            "language": "EN",
            "genres": ["fantasy", "Not a genre of ours", "Fantasy"],
        }
    )
    res, fake = post_with([reply], reader, COVER_URL, {"image": photo()}, format="multipart")
    assert res.status_code == 200
    fantasy = Genre.objects.get(name="Fantasy")
    assert res.data == {
        "title": "The Hobbit",
        "series": "",
        "author": "J.R.R. Tolkien",
        "language": "EN",
        "genre_ids": [fantasy.id],  # unknown genres dropped, no duplicates
        "genre_names": ["Fantasy"],
    }
    body = fake.requests[0]
    assert body["generationConfig"]["responseMimeType"] == "application/json"
    picture = body["contents"][0]["parts"][0]["inlineData"]
    assert picture["mimeType"] == "image/jpeg"
    sent = Image.open(io.BytesIO(base64.b64decode(picture["data"])))
    assert max(sent.size) == 1024  # made smaller before it is sent


def test_read_cover_not_a_cover(ai_key, reader):
    reply = json_reply({"found": False, "title": "", "author": "", "language": "OTHER", "genres": []})
    res, _ = post_with([reply], reader, COVER_URL, {"image": photo()}, format="multipart")
    assert res.status_code == 422


def test_read_cover_without_ai(no_ai, reader):
    res, _ = post_with([], reader, COVER_URL, {"image": photo()}, format="multipart")
    assert res.status_code == 503


def test_read_cover_quota_used_up(ai_key, reader):
    error = urllib.error.HTTPError("u", 429, "Too many", {}, None)
    res, _ = post_with([error], reader, COVER_URL, {"image": photo()}, format="multipart")
    assert res.status_code == 503


def test_read_cover_needs_a_picture(ai_key, reader):
    res, _ = post_with([], reader, COVER_URL, {}, format="multipart")
    assert res.status_code == 400
    bad = SimpleUploadedFile("x.png", b"not an image", content_type="image/png")
    res, _ = post_with([], reader, COVER_URL, {"image": bad}, format="multipart")
    assert res.status_code == 422


def test_read_cover_needs_login(client):
    assert client.post(COVER_URL).status_code == 401


# ------------------------------------------------------------------ ask about the site


def test_ask_sends_the_guide_and_the_chat(ai_key, reader):
    history = [
        {"from": "bazz", "text": "Hi, I'm Bazz!"},  # a chat for Gemini starts with the reader
        {"from": "me", "text": "Hello"},
        {"from": "bazz", "text": "Hi again"},
    ]
    res, fake = post_with(
        [text_reply("Press TRADE in the chat.")],
        reader,
        ASK_URL,
        {"question": "How do I trade?", "history": history},
        format="json",
        HTTP_ACCEPT_LANGUAGE="he",
    )
    assert res.data == {
        "answer": "Press TRADE in the chat.",
        "suggestions": [],
        "market_query": "",
    }
    body = fake.requests[0]
    assert "TRADE" in body["systemInstruction"]["parts"][0]["text"]
    assert [c["role"] for c in body["contents"]] == ["user", "model", "user"]
    last = body["contents"][-1]["parts"][0]["text"]
    assert "reply_language: Hebrew" in last and "reader_gender: female" in last and "How do I trade?" in last
    assert "Rina" not in json.dumps(body) and "reader@example.com" not in json.dumps(body)


def test_ask_only_the_ai_answers(no_ai, reader):
    res, _ = post_with([], reader, ASK_URL, {"question": "how does a trade work?"}, format="json")
    assert res.status_code == 503 and "Bazz can't answer right now" in res.data["detail"]
    res = client_for(reader).post(ASK_URL, {"question": "איך מחליפים?"}, format="json", HTTP_ACCEPT_LANGUAGE="he")
    assert "באז לא יכול לענות כרגע" in res.data["detail"]


@pytest.mark.parametrize("reply", [urllib.error.URLError("down"), text_reply("")])
def test_ask_when_the_ai_fails(ai_key, reader, reply):
    res, _ = post_with([reply], reader, ASK_URL, {"question": "What is a bundle?"}, format="json")
    assert res.status_code == 503


# ------------------------------------------------------------------ books described in plain words


@pytest.fixture
def shelf(django_user_model):
    """Another reader's books for sale: 4 Hebrew fantasy books (20, 30, 40, 50) and an English history book (60)."""
    seller = django_user_model.objects.create_user(email="s@example.com", password="x-Strong-pass-1", display_name="S")
    fantasy, history = Genre.objects.get(name="Fantasy"), Genre.objects.get(name="History")
    for i, price in enumerate([20, 30, 40, 50], start=1):
        add_book(seller, f"Dragon {i}", "HE", price, fantasy)
    add_book(seller, "Sapiens", "EN", 60, history)
    return seller


def add_book(owner, title, language, price, genre):
    book = Listing.objects.create(
        owner=owner, library="SELL", title=title, author="A. Writer", language=language, price=price, condition="GOOD"
    )
    book.genres.add(genre)
    return book


def titles(res):
    return [s["listing"]["title"] for s in res.data["suggestions"]]


def test_ask_finds_described_books(ai_key, reader, shelf):
    fantasy = Genre.objects.get(name="Fantasy")
    add_book(reader, "My own dragon", "HE", 10, fantasy)  # never suggested to its owner
    reply = json_reply(
        {
            "kind": "books",
            "answer": "",
            "search": "",
            "languages": ["HE"],
            "genres": ["Fantasy", "Unknown"],
            "conditions": [],
            "bundle": "any",
            "min_price": None,
            "max_price": 50,
            "ordering": "price",
        }
    )
    res, fake = post_with([reply], reader, ASK_URL, {"question": "cheap hebrew fantasy up to 50"}, format="json")
    assert titles(res) == ["Dragon 1", "Dragon 2", "Dragon 3"]
    assert res.data["suggestions"][0]["reason"] == "Fantasy"
    assert res.data["market_query"] == f"language=HE&genre={fantasy.id}&max_price=50&ordering=price"
    assert "Science Fiction" in fake.requests[0]["systemInstruction"]["parts"][0]["text"]  # our genres are sent


def test_ask_nothing_found(ai_key, reader, shelf):
    reply = json_reply({"kind": "books", "answer": "", "search": "Harry Potter"})
    res, _ = post_with([reply], reader, ASK_URL, {"question": "harry potter"}, format="json")
    assert titles(res) == [] and res.data["market_query"] == ""
    assert "Nothing like that" in res.data["answer"]


def test_filters_are_checked(db):
    filters = market_query.clean(
        {
            "search": "Harry Potter",
            "languages": ["HE", "HE", "XX"],
            "genres": ["Fantasy", "Unknown"],
            "conditions": ["GOOD"],
            "bundle": "only",
            "min_price": 80,
            "max_price": 20.4,
            "ordering": "sideways",
        }
    )
    assert filters == {
        "search": "Harry Potter",
        "language": ["HE"],
        "genre": [Genre.objects.get(name="Fantasy").id],
        "condition": ["GOOD"],
        "is_bundle": "true",
        "min_price": "20",  # min and max were the wrong way round
        "max_price": "80",
        "ordering": "newest",
    }
