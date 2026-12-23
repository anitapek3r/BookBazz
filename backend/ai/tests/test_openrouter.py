"""
OpenRouter: the same agent, chat and cover reader, answered through its chat format. The network is faked; we check what
is sent (messages, tools, JSON schema, picture) and how answers and errors come back.
"""

import json
import urllib.error
from unittest import mock

import pytest

from ai import gemini, openrouter
from ai.agent import MAX_STEPS
from ai.site_help import SCHEMA

from .test_agent import client_for, make, reader, seller  # noqa: F401
from .test_helpers import photo


@pytest.fixture(autouse=True)
def openrouter_key(settings):
    settings.OPENROUTER_API_KEY = "or-key"
    settings.OPENROUTER_MODEL = "maker/cheap-model"
    settings.OPENROUTER_SHELF_MODEL = "maker/strong-model"
    settings.GEMINI_API_KEY = "test-key"  # OpenRouter is preferred when both are set


class FakeOpenRouter:
    def __init__(self, replies):
        self.replies, self.requests, self.headers = list(replies), [], []

    def __call__(self, request, timeout=None):
        assert request.full_url == openrouter.API_URL
        self.requests.append(json.loads(request.data))
        self.headers.append(request.headers)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        body = json.dumps(reply).encode()
        return mock.MagicMock(__enter__=lambda s: mock.MagicMock(read=lambda: body), __exit__=lambda *a: False)


def answer(content=None, calls=()):
    message = {"role": "assistant", "content": content}
    if calls:
        message["tool_calls"] = [
            {"id": f"x{i}", "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}
            for i, (name, args) in enumerate(calls)
        ]
    return {"choices": [{"message": message}]}


def post(replies, user, url, data, **kwargs):
    fake = FakeOpenRouter(replies)
    with mock.patch("urllib.request.urlopen", fake):
        return client_for(user).post(url, data, **kwargs), fake


def test_agent_searches_and_recommends(reader, seller):  # noqa: F811
    dune = make(seller, "Dune")
    replies = [
        answer(calls=[("search_market", {"text": "Dune"}), ("search_market", {})]),
        answer(calls=[("recommend", {"message": "Hi!", "picks": [{"listing_id": dune.id, "reason": "Sand."}]})]),
    ]
    res, fake = post(replies, reader, "/api/agent/suggest/", {"mode": "like", "language": "EN"}, format="json")
    assert res.data["source"] == "ai" and res.data["suggestions"][0]["listing"]["id"] == dune.id
    first, second = fake.requests
    assert fake.headers[0]["Authorization"] == "Bearer or-key"
    assert first["model"] == "maker/cheap-model" and first["tool_choice"] == "required"
    assert [t["function"]["name"] for t in first["tools"]] == ["search_market", "recommend"]
    assert first["messages"][0]["role"] == "system"
    # the model's two calls come back with the two tool answers, matched by id
    calls, *results = second["messages"][2:]
    assert [c["id"] for c in calls["tool_calls"]] == [r["tool_call_id"] for r in results]
    assert "Dune" in results[0]["content"]
    assert "reader@example.com" not in json.dumps(first)


def test_last_step_must_recommend():
    config = {"functionCallingConfig": {"mode": "ANY", "allowedFunctionNames": ["recommend"]}}
    tools = [{"functionDeclarations": [{"name": "recommend", "parameters": {}}]}]
    fake = FakeOpenRouter([answer(calls=[("recommend", {})])])
    with mock.patch("urllib.request.urlopen", fake):
        gemini.generate([{"role": "user", "parts": [{"text": "hi"}]}], tools=tools, tool_config=config)
    assert fake.requests[0]["tool_choice"] == {"type": "function", "function": {"name": "recommend"}}


def test_chat_answer_is_strict_json(reader):  # noqa: F811
    reply = answer(json.dumps({"kind": "question", "answer": "Press TRADE."}))
    res, fake = post([reply], reader, "/api/agent/ask/", {"question": "How do I trade?"}, format="json")
    assert res.data["answer"] == "Press TRADE."
    schema = fake.requests[0]["response_format"]["json_schema"]
    assert schema["strict"] is True
    assert schema["schema"]["properties"]["max_price"] == {"type": ["number", "null"]}
    assert schema["schema"]["additionalProperties"] is False
    assert schema["schema"]["required"] == list(SCHEMA["properties"])


def test_cover_photo_is_sent(reader):  # noqa: F811
    data = {"found": True, "title": "Dune", "series": "", "author": "Frank Herbert", "language": "EN", "genres": []}
    res, fake = post([answer(json.dumps(data))], reader, "/api/ai/read-cover/", {"image": photo()}, format="multipart")
    assert res.data["title"] == "Dune"
    picture, text = fake.requests[0]["messages"][0]["content"]
    assert picture["image_url"]["url"].startswith("data:image/jpeg;base64,") and text["type"] == "text"
    assert fake.requests[0]["model"] == "maker/cheap-model"
    assert fake.requests[0]["reasoning"] == {"effort": "none"}


def test_a_shelf_is_read_by_the_stronger_model(reader):  # noqa: F811
    """R14 of docs/spiral/turn-1.md. Stronger models refuse a request with thinking switched off."""
    books = [{"title": "Dune", "author": "Frank Herbert", "language": "EN"}]
    reply = answer(json.dumps({"books": books}))
    res, fake = post([reply], reader, "/api/ai/read-shelf/", {"image": photo()}, format="multipart")
    assert res.data == {"books": [{**books[0], "owned": False}]}
    assert fake.requests[0]["model"] == "maker/strong-model"
    assert fake.requests[0]["reasoning"] == {"effort": "low"}


@pytest.mark.parametrize(
    "reply",
    [
        urllib.error.HTTPError("u", 402, "Payment Required", {}, None),
        urllib.error.HTTPError("u", 500, "Oops", {}, None),
        urllib.error.URLError("down"),
        {"error": {"message": "the host failed"}},
        answer(""),
        answer("not json"),
    ],
)
def test_problems_are_503(reader, reply):  # noqa: F811
    res, _ = post([reply], reader, "/api/agent/ask/", {"question": "hi"}, format="json")
    assert res.status_code == 503


def test_plain_text_is_reminded_to_use_the_tools(reader, seller):  # noqa: F811
    """Some hosts can't force a tool call, so the model may just talk: it gets a reminder, not an error."""
    dune = make(seller, "Dune")
    replies = [
        answer("Let me look!"),
        answer(calls=[("search_market", {})]),
        answer(calls=[("recommend", {"message": "Hi!", "picks": [{"listing_id": dune.id, "reason": "Sand."}]})]),
    ]
    res, fake = post(replies, reader, "/api/agent/suggest/", {"mode": "like", "language": "EN"}, format="json")
    assert res.data["suggestions"][0]["listing"]["id"] == dune.id
    assert fake.requests[1]["messages"][-1] == {
        "role": "user",
        "content": "Use the tools. Give your answer with recommend.",
    }
    assert "provider" not in fake.requests[0]  # demanding tool_choice support would leave no host for some models


def test_a_model_that_never_recommends_is_stopped(reader):  # noqa: F811
    replies = [answer(calls=[("search_market", {})])] * 50
    res, fake = post(replies, reader, "/api/agent/suggest/", {"mode": "like", "language": "EN"}, format="json")
    assert res.status_code == 503 and len(fake.requests) == MAX_STEPS


def test_agent_starts_with_fitting_books(reader, seller):  # noqa: F811
    """The model can pick at once from the books it is given; they follow the chosen language."""
    dune = make(seller, "Dune")
    hebrew = make(seller, "חולית", language="HE")
    pick = answer(calls=[("recommend", {"message": "Hi!", "picks": [{"listing_id": hebrew.id, "reason": "Sand."}]})])
    res, fake = post([pick], reader, "/api/agent/suggest/", {"mode": "like", "language": "HE"}, format="json")
    assert [s["listing"]["id"] for s in res.data["suggestions"]] == [hebrew.id]
    request = json.loads(fake.requests[0]["messages"][1]["content"].split("\n", 1)[1])
    assert [b["listing_id"] for b in request["books_for_sale"]] == [hebrew.id] != [dune.id]
