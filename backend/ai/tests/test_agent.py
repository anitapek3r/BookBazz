"""
The AI book agent. Gemini is faked: each test scripts its replies and records what we sent,
so the agent loop, the safety checks on its picks and every fallback are tested without a key or internet.
"""

import json
import urllib.error
from decimal import Decimal
from unittest import mock

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from rest_framework.test import APIClient

from ai import agent, gemini
from books import services
from books.models import BundleItem, Genre, Listing

User = get_user_model()
URL = "/api/agent/suggest/"


@pytest.fixture(autouse=True)
def clear_cache():
    cache.clear()  # throttle counters
    yield
    cache.clear()


@pytest.fixture
def reader(db):
    return User.objects.create_user(email="reader@example.com", password="x-Strong-pass-1", display_name="Rina")


@pytest.fixture
def seller(db):
    return User.objects.create_user(email="seller@example.com", password="x-Strong-pass-1", display_name="Sam")


def make(owner, title, library="SELL", genres=("Fantasy",), language="EN", author="Someone", bundle=None):
    listing = Listing.objects.create(
        owner=owner,
        library=library,
        title=title,
        author=author,
        condition="GOOD",
        language=language,
        price=Decimal("30"),
        is_bundle=bool(bundle),
    )
    listing.genres.set(Genre.objects.filter(name__in=genres))
    for i, t in enumerate(bundle or []):
        BundleItem.objects.create(listing=listing, title=t, position=i)
    return listing


def client_for(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


# ------------------------------------------------------------------ fake Gemini


class FakeGemini:
    """Replaces urlopen: returns the scripted replies in order and keeps every request body."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.requests = []

    def __call__(self, request, timeout=None):
        self.requests.append(json.loads(request.data))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        body = json.dumps({"candidates": [{"content": reply}]}).encode()
        return mock.MagicMock(__enter__=lambda s: mock.MagicMock(read=lambda: body), __exit__=lambda *a: False)


def call(name, **args):
    return {"role": "model", "parts": [{"functionCall": {"name": name, "args": args}, "thoughtSignature": "sig"}]}


@pytest.fixture
def ai_key(settings):
    settings.GEMINI_API_KEY = "test-key"
    settings.GEMINI_MODEL = "gemini-test"


def run_with(replies, user, mode="like", language="EN"):
    fake = FakeGemini(replies)
    with mock.patch("ai.gemini.urllib.request.urlopen", fake):
        res = client_for(user).post(URL, {"mode": mode, "language": language}, format="json")
    return res, fake


# ------------------------------------------------------------------ built-in (no key)


def test_builtin_like_uses_wishlist_and_bundles(reader, seller):
    make(reader, "The Two Towers", library="BUY")
    lotr = make(seller, "The Lord of the Rings", bundle=["The Fellowship of the Ring", "The Two Towers"])
    make(seller, "Random cookbook", genres=("Cooking",), author="A Chef")
    res = client_for(reader).post(URL, {"mode": "like", "language": "EN"}, format="json")
    assert res.status_code == 200
    assert res.data["source"] == "builtin" and res.data["ai_enabled"] is False
    picks = res.data["suggestions"]
    assert picks[0]["listing"]["id"] == lotr.id
    assert "inside this bundle" in picks[0]["reason"]
    assert all(p["listing"]["title"] != "Random cookbook" for p in picks)  # no genre or wishlist link


def test_builtin_respects_language_own_books_and_bought(reader, seller):
    make(reader, "Wanted", library="BUY")
    make(seller, "Wanted", language="HE")  # wrong language
    make(reader, "Wanted")  # my own listing
    services.close_listing(make(reader, "Already read", library="BUY"), Decimal("10"))
    make(seller, "Already read")  # I bought it already
    res = client_for(reader).post(URL, {"mode": "like", "language": "EN"}, format="json")
    assert res.data["suggestions"] == []
    assert "couldn't find" in res.data["message"]
    # with "any language" the Hebrew copy is fine
    res = client_for(reader).post(URL, {"mode": "like", "language": "ANY"}, format="json")
    assert [p["listing"]["language"] for p in res.data["suggestions"]] == ["HE"]


def test_builtin_new_genre_skips_known_genres(reader, seller):
    make(reader, "Some fantasy", library="BUY", genres=("Fantasy",))
    make(seller, "More fantasy", genres=("Fantasy",))
    poetry = make(seller, "Poems", genres=("Poetry",))
    res = client_for(reader).post(URL, {"mode": "new", "language": "EN"}, format="json")
    assert [p["listing"]["id"] for p in res.data["suggestions"]] == [poetry.id]
    assert "Poetry" in res.data["suggestions"][0]["reason"]


@pytest.mark.parametrize("body", [{"mode": "x", "language": "EN"}, {"mode": "like", "language": "FR"}, {}])
def test_bad_request(reader, body):
    assert client_for(reader).post(URL, body, format="json").status_code == 400


def test_requires_login(db):
    assert APIClient().post(URL, {"mode": "like", "language": "EN"}, format="json").status_code == 401


# ------------------------------------------------------------------ Gemini agent


def test_gemini_agent_searches_then_recommends_only_real_listings(ai_key, reader, seller):
    make(reader, "Mistborn", library="BUY")
    mistborn = make(seller, "Mistborn")
    elantris = make(seller, "Elantris")
    mine = make(reader, "My own fantasy")
    hebrew = make(seller, "Hebrew fantasy", language="HE")

    replies = [
        call("search_market", genre="Fantasy"),
        call(
            "recommend",
            message="Two fantasy picks!",
            picks=[
                {"listing_id": mistborn.id, "reason": "It's on your wishlist."},
                {"listing_id": 999999, "reason": "Made up"},  # never returned by the tool
                {"listing_id": mine.id, "reason": "Your own book"},  # the reader's own listing
                {"listing_id": hebrew.id, "reason": "Wrong language"},
                {"listing_id": mistborn.id, "reason": "Duplicate"},
                {"listing_id": elantris.id, "reason": "Same author vibe."},
            ],
        ),
    ]
    res, fake = run_with(replies, reader)
    assert res.status_code == 200
    assert res.data["source"] == "gemini"
    assert res.data["message"] == "Two fantasy picks!"
    assert [(s["listing"]["id"], s["reason"]) for s in res.data["suggestions"]] == [
        (mistborn.id, "It's on your wishlist."),
        (elantris.id, "Same author vibe."),
    ]

    first, second = fake.requests
    assert first["tools"][0]["functionDeclarations"][0]["name"] == "search_market"
    assert first["toolConfig"]["functionCallingConfig"]["mode"] == "ANY"
    profile = json.loads(first["contents"][0]["parts"][0]["text"].split("\n", 1)[1])
    assert profile["reader"]["wishlist"] == [{"title": "Mistborn", "author": "Someone"}]
    assert "reader@example.com" not in json.dumps(first)  # no personal data goes to the AI
    # the model's turn is sent back unchanged (thought signature included), then the tool result
    assert second["contents"][1]["parts"][0]["thoughtSignature"] == "sig"
    tool_answer = second["contents"][2]["parts"][0]["functionResponse"]
    assert tool_answer["name"] == "search_market"
    found = {r["listing_id"] for r in tool_answer["response"]["results"]}
    assert found == {mistborn.id, elantris.id}  # language enforced, own book excluded


def test_gemini_must_recommend_after_max_searches(ai_key, reader, seller):
    book = make(seller, "Dune", genres=("Science Fiction",))
    replies = [call("search_market", text="x")] * agent.MAX_SEARCHES + [
        call("recommend", message="ok", picks=[{"listing_id": book.id, "reason": "r"}])
    ]
    replies[0] = call("search_market", text="Dune")
    res, fake = run_with(replies, reader, language="ANY")
    assert res.data["source"] == "gemini"
    last = fake.requests[-1]["toolConfig"]["functionCallingConfig"]
    assert last["allowedFunctionNames"] == ["recommend"]


def test_gemini_new_mode_drops_known_genres(ai_key, reader, seller):
    make(reader, "Liked", library="BUY", genres=("Fantasy",))
    same = make(seller, "Fantasy again", genres=("Fantasy",))
    fresh = make(seller, "History book", genres=("History",))
    replies = [
        call("search_market"),
        call(
            "recommend",
            message="New!",
            picks=[
                {"listing_id": same.id, "reason": "not new"},
                {"listing_id": fresh.id, "reason": "Try History!"},
            ],
        ),
    ]
    res, _ = run_with(replies, reader, mode="new")
    assert [s["listing"]["id"] for s in res.data["suggestions"]] == [fresh.id]


def test_quota_used_up_falls_back_to_builtin(ai_key, reader, seller):
    make(reader, "Dune", library="BUY")
    dune = make(seller, "Dune")
    quota = urllib.error.HTTPError(URL, 429, "Too Many Requests", {}, None)
    res, _ = run_with([quota], reader)
    assert res.status_code == 200
    assert res.data["source"] == "builtin" and res.data["ai_enabled"] is True
    assert res.data["suggestions"][0]["listing"]["id"] == dune.id


def test_only_invented_picks_falls_back_to_builtin(ai_key, reader, seller):
    make(reader, "Dune", library="BUY")
    make(seller, "Dune")
    res, _ = run_with([call("recommend", message="Trust me", picks=[{"listing_id": 4242, "reason": "?"}])], reader)
    assert res.data["source"] == "builtin"


def test_plain_text_answer_falls_back(ai_key, reader, seller):
    make(reader, "Dune", library="BUY")
    make(seller, "Dune")
    res, _ = run_with([{"role": "model", "parts": [{"text": "You should read Dune!"}]}], reader)
    assert res.data["source"] == "builtin"


def test_gemini_disabled_without_key(settings):
    settings.GEMINI_API_KEY = ""
    assert gemini.enabled() is False
    with pytest.raises(gemini.AIUnavailable):
        gemini.generate([{"role": "user", "parts": [{"text": "hi"}]}])


def test_show_me_more_skips_books_already_shown(reader, seller):
    make(reader, "Liked", library="BUY", genres=("Fantasy",))
    books = [make(seller, f"Fantasy {i}") for i in range(5)]
    client = client_for(reader)
    first = client.post(URL, {"mode": "like", "language": "EN"}, format="json").data["suggestions"]
    shown = [s["listing"]["id"] for s in first]
    assert len(shown) == 3
    more = client.post(URL, {"mode": "like", "language": "EN", "exclude": shown}, format="json").data
    assert {s["listing"]["id"] for s in more["suggestions"]} == {b.id for b in books} - set(shown)
    done = client.post(URL, {"mode": "like", "language": "EN", "exclude": [b.id for b in books]}, format="json").data
    assert done["suggestions"] == [] and "everything" in done["message"]


# ------------------------------------------------------------------ random books


def test_random_picks_three_from_the_market_without_ai(ai_key, reader, seller):
    books = {make(seller, f"Book {i}").id for i in range(5)}
    make(seller, "Hebrew book", language="HE")
    make(reader, "My own book")
    fake = FakeGemini([])  # no replies scripted: any Gemini call would fail the test
    with mock.patch("ai.gemini.urllib.request.urlopen", fake):
        res = client_for(reader).post(URL, {"mode": "random", "language": "EN"}, format="json")
    assert res.status_code == 200 and fake.requests == []
    assert res.data["source"] == "random"
    picks = [s["listing"]["id"] for s in res.data["suggestions"]]
    assert len(picks) == 3 and len(set(picks)) == 3 and set(picks) <= books
    assert res.data["message"].startswith("Here are 3 random books in English")


def test_random_in_one_genre_and_show_me_more(reader, seller):
    poems = {make(seller, f"Poems {i}", genres=("Poetry",)).id for i in range(4)}
    make(seller, "Not poetry", genres=("Fantasy",))
    poetry = Genre.objects.get(name="Poetry")
    client = client_for(reader)
    first = client.post(URL, {"mode": "random", "language": "ANY", "genre": poetry.id}, format="json").data
    shown = [s["listing"]["id"] for s in first["suggestions"]]
    assert len(shown) == 3 and set(shown) <= poems
    assert first["suggestions"][0]["reason"] == "A random Poetry pick."
    more = client.post(
        URL, {"mode": "random", "language": "ANY", "genre": poetry.id, "exclude": shown}, format="json"
    ).data
    assert {s["listing"]["id"] for s in more["suggestions"]} == poems - set(shown)
    done = client.post(
        URL, {"mode": "random", "language": "ANY", "genre": poetry.id, "exclude": list(poems)}, format="json"
    ).data
    assert done["suggestions"] == [] and "every Poetry book" in done["message"]


def test_random_skips_books_already_bought(reader, seller):
    services.close_listing(make(reader, "Read it", library="BUY"), Decimal("10"))
    make(seller, "Read it")
    res = client_for(reader).post(URL, {"mode": "random", "language": "EN"}, format="json")
    assert res.data["suggestions"] == [] and "no books in English" in res.data["message"]


def test_random_unknown_genre_is_400(reader):
    res = client_for(reader).post(URL, {"mode": "random", "language": "EN", "genre": 99999}, format="json")
    assert res.status_code == 400


# ------------------------------------------------------------------ "Something I'll like" in chosen genres


def genre_ids(*names):
    return list(Genre.objects.filter(name__in=names).values_list("id", flat=True))


def test_builtin_like_only_returns_the_chosen_genres(reader, seller):
    make(reader, "Wished thriller", library="BUY", genres=("Mystery & Thriller",))
    make(seller, "Wished thriller", genres=("Mystery & Thriller",))  # on the wishlist, but not a chosen genre
    poems = make(seller, "Poems", genres=("Poetry",), author="A Poet")
    cosy = make(seller, "Cosy fantasy", genres=("Fantasy", "Romance"), author="A Storyteller")
    body = {"mode": "like", "language": "EN", "genres": genre_ids("Poetry", "Fantasy")}
    res = client_for(reader).post(URL, body, format="json")
    assert res.status_code == 200
    assert {s["listing"]["id"] for s in res.data["suggestions"]} == {poems.id, cosy.id}
    reasons = {s["listing"]["id"]: s["reason"] for s in res.data["suggestions"]}
    assert reasons[poems.id] == "A Poetry book, like you asked."
    assert reasons[cosy.id] == "A Fantasy book, like you asked."
    assert res.data["message"] == "Here are some Fantasy and Poetry books for you:"


def test_builtin_like_ranks_taste_first_within_the_chosen_genres(reader, seller):
    make(reader, "Mistborn", library="BUY", genres=("Fantasy",))
    other = make(seller, "Some fantasy", genres=("Fantasy",))
    wished = make(seller, "Mistborn", genres=("Fantasy",))
    res = client_for(reader).post(
        URL, {"mode": "like", "language": "EN", "genres": genre_ids("Fantasy")}, format="json"
    )
    assert [s["listing"]["id"] for s in res.data["suggestions"]] == [wished.id, other.id]


def test_like_with_genres_and_nothing_found(reader, seller):
    make(seller, "Poems", genres=("Poetry",))
    res = client_for(reader).post(
        URL, {"mode": "like", "language": "EN", "genres": genre_ids("Cooking")}, format="json"
    )
    assert res.data["suggestions"] == []
    assert res.data["message"] == "I couldn't find a matching Cooking book in English in the Market right now."


def test_gemini_like_is_limited_to_the_chosen_genres(ai_key, reader, seller):
    poems = make(seller, "Poems", genres=("Poetry",))
    thriller = make(seller, "Thriller", genres=("Mystery & Thriller",))
    replies = [
        call("search_market", genre="Mystery & Thriller"),  # asks outside the chosen genres: gets nothing
        call("search_market"),
        call(
            "recommend",
            message="Poetry for you!",
            picks=[
                {"listing_id": thriller.id, "reason": "Not a chosen genre"},
                {"listing_id": poems.id, "reason": "Lovely verses."},
            ],
        ),
    ]
    fake = FakeGemini(replies)
    with mock.patch("ai.gemini.urllib.request.urlopen", fake):
        res = client_for(reader).post(
            URL, {"mode": "like", "language": "EN", "genres": genre_ids("Poetry")}, format="json"
        )
    assert res.data["source"] == "gemini"
    assert [s["listing"]["id"] for s in res.data["suggestions"]] == [poems.id]
    request = json.loads(fake.requests[0]["contents"][0]["parts"][0]["text"].split("\n", 1)[1])
    assert request["chosen_genres"] == ["Poetry"] and request["available_genres"] == ["Poetry"]
    first_search = fake.requests[1]["contents"][2]["parts"][0]["functionResponse"]["response"]["results"]
    second_search = fake.requests[2]["contents"][4]["parts"][0]["functionResponse"]["response"]["results"]
    assert first_search == [] and [r["listing_id"] for r in second_search] == [poems.id]


def test_genres_only_count_for_like(reader, seller):
    make(reader, "Some fantasy", library="BUY", genres=("Fantasy",))
    poems = make(seller, "Poems", genres=("Poetry",))
    # "new" ignores genres: it looks for genres the reader hasn't read
    res = client_for(reader).post(URL, {"mode": "new", "language": "EN", "genres": genre_ids("Fantasy")}, format="json")
    assert [s["listing"]["id"] for s in res.data["suggestions"]] == [poems.id]


def test_unknown_genre_id_is_400(reader):
    res = client_for(reader).post(URL, {"mode": "like", "language": "EN", "genres": [99999]}, format="json")
    assert res.status_code == 400
