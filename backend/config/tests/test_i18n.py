"""The site language (English / Hebrew) on the server: the React app sends Accept-Language with every request."""

import importlib.util
import json
from pathlib import Path
from unittest import mock

import polib
import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from ai.tests.test_agent import FakeGemini, call, make

User = get_user_model()
BACKEND = Path(__file__).resolve().parents[2]


def client(user=None, language="he"):
    c = APIClient(HTTP_ACCEPT_LANGUAGE=language)
    if user:
        c.force_authenticate(user)
    return c


@pytest.fixture
def noa(db):
    return User.objects.create_user(email="noa@example.com", password="x-Strong-pass-1", display_name="Noa")


@pytest.fixture
def sam(db):
    return User.objects.create_user(email="sam@example.com", password="x-Strong-pass-1", display_name="Sam")


# ------------------------------------------------------------------ errors


def test_errors_follow_accept_language(noa):
    body = {"library": "BUY", "title": "Dune", "author": "Herbert", "language": "EN", "genres": []}
    hebrew = client(noa, "he").post("/api/listings/", body, format="json")
    english = client(noa, "en").post("/api/listings/", body, format="json")
    assert hebrew.status_code == english.status_code == 400
    assert hebrew.data["genres"] == ["יש לבחור לפחות ז׳אנר אחד."]
    assert english.data["genres"] == ["Choose at least one genre."]


def test_django_and_drf_messages_in_hebrew(noa):
    res = client(None, "he").post(
        "/api/auth/register/", {"email": "noa@example.com", "display_name": "", "password": "123"}, format="json"
    )
    assert res.data["gender"] == ["זהו שדה חובה."]
    assert res.data["email"] == ["כבר קיים חשבון עם האימייל הזה."]  # ours
    assert res.data["display_name"] == ["השדה הזה לא יכול להיות ריק."]  # DRF message, Hebrew from our catalogue
    # Django's password rules run only when every field is valid
    weak = client(None, "he").post(
        "/api/auth/register/",
        {"email": "new@example.com", "display_name": "New", "gender": "F", "password": "123", "accept_terms": True},
        format="json",
    )
    assert "הסיסמה קצרה מדי. היא צריכה להכיל לפחות 8 תווים." in weak.data["non_field_errors"]  # added to Django's


def test_unknown_language_falls_back_to_english(noa):
    res = client(noa, "fr").post("/api/listings/", {"library": "BUY"}, format="json")
    assert res.data["title"] == ["This field is required."]


def test_trade_errors_in_hebrew(noa, sam):
    book = make(sam, "Dune")
    conversation = client(noa).post("/api/conversations/", {"listing_id": book.id}, format="json").data["id"]
    client(noa).post(f"/api/conversations/{conversation}/trade/")
    again = client(noa, "he").post(f"/api/conversations/{conversation}/trade/")
    assert again.status_code == 400
    assert again.data["detail"] == "כבר יש בקשת החלפה פתוחה בצ׳אט הזה."


# ------------------------------------------------------------------ Bazz


def test_builtin_bazz_answers_in_hebrew_with_translated_genres(noa, sam):
    make(sam, "Poems", genres=("Poetry",), author="A Poet")
    res = client(noa, "he").post(
        "/api/agent/suggest/", {"mode": "like", "language": "EN", "genres": [_genre_id("Poetry")]}, format="json"
    )
    assert res.data["message"] == "הנה כמה ספרי שירה בשבילך:"
    assert res.data["suggestions"][0]["reason"] == "ספר שירה, כמו שביקשת."


def test_random_bazz_in_hebrew_with_plural(noa, sam):
    make(sam, "One", genres=("Fantasy",))
    make(sam, "Two", genres=("Fantasy",))
    res = client(noa, "he").post("/api/agent/suggest/", {"mode": "random", "language": "ANY"}, format="json")
    assert res.data["message"] == "הנה 2 ספרים אקראיים בכל שפה:"
    one = client(noa, "he").post(
        "/api/agent/suggest/", {"mode": "random", "language": "HE", "genre": _genre_id("Fantasy")}, format="json"
    )
    assert one.data["message"] == "אין כרגע ספרי פנטזיה בעברית למכירה. אפשר לנסות ז׳אנר אחר!"


def test_gemini_is_asked_to_reply_in_the_site_language(settings, noa, sam):
    settings.GEMINI_API_KEY = "test-key"
    noa.gender = "F"  # Hebrew "you" differs for a woman and a man; only the gender is sent, never name or email
    noa.save()
    book = make(sam, "Dune", genres=("Science Fiction",))
    for language, expected in (("he", "Hebrew"), ("en", "English")):
        fake = FakeGemini(
            [call("search_market"), call("recommend", message="!", picks=[{"listing_id": book.id, "reason": "r"}])]
        )
        with mock.patch("ai.gemini.urllib.request.urlopen", fake):
            client(noa, language).post("/api/agent/suggest/", {"mode": "like", "language": "EN"}, format="json")
        request = json.loads(fake.requests[0]["contents"][0]["parts"][0]["text"].split("\n", 1)[1])
        assert request["reply_language"] == expected
        assert request.get("reader_gender") == ("female" if language == "he" else None)  # only when it is needed
        assert "Noa" not in json.dumps(request) and noa.email not in json.dumps(request)
        assert request["language"] == "English"  # the book language is always told to the model in English


def _genre_id(name):
    from books.models import Genre

    return Genre.objects.get(name=name).id


# ------------------------------------------------------------------ city names


def test_city_search_asks_openstreetmap_in_the_site_language(noa):
    with mock.patch("users.places._fetch", return_value=[]) as fetch:
        client(noa, "he").get("/api/places/search/", {"q": "haifa"})
        client(noa, "en").get("/api/places/search/", {"q": "haifa"})
        client(noa, "he").get("/api/places/search/", {"q": "haifa"})  # cached per language
    assert [c.args for c in fetch.call_args_list] == [("haifa", "he"), ("haifa", "en")]


# ------------------------------------------------------------------ the catalogue itself


def test_every_server_text_has_hebrew_and_the_mo_file_is_fresh():
    spec = importlib.util.spec_from_file_location(
        "compile_translations", BACKEND / "scripts" / "compile_translations.py"
    )
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    po = polib.pofile(str(script.PO))
    assert script.problems(po) == []
    compiled = BACKEND / "locale" / "test.mo"
    try:
        po.save_as_mofile(str(compiled))
        assert compiled.read_bytes() == script.MO.read_bytes(), "run: python scripts/compile_translations.py"
    finally:
        compiled.unlink(missing_ok=True)
