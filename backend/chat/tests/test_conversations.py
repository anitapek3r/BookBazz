from decimal import Decimal

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from books import services as book_services
from chat import services
from chat.models import Conversation, Message

from .conftest import client_for, photo

URL = "/api/conversations/"


def start(user, listing):
    return client_for(user).post(URL, {"listing_id": listing.id}, format="json")


def send(user, conversation_id, **data):
    fmt = "multipart" if "image" in data else "json"
    return client_for(user).post(f"{URL}{conversation_id}/messages/", data, format=fmt)


def messages(user, conversation_id, **params):
    return client_for(user).get(f"{URL}{conversation_id}/messages/", params)


# ---------------------------------------------------------------- starting a chat


def test_buyer_starts_chat_from_listing(buyer, seller, listing):
    res = start(buyer, listing)
    assert res.status_code == 201, res.data
    assert res.data["other_user"] == {"id": seller.id, "display_name": "Sara", "gender": "", "picture": None}
    assert res.data["listing"]["title"] == "Dune"
    assert res.data["my_role"] == "BUYER"
    assert res.data["unread_count"] == 0
    assert res.data["last_message"] is None


def test_starting_again_reuses_the_same_chat(buyer, listing):
    first = start(buyer, listing)
    second = start(buyer, listing)
    assert second.status_code == 200
    assert first.data["id"] == second.data["id"]
    assert Conversation.objects.count() == 1


def test_cannot_message_yourself(seller, listing):
    assert start(seller, listing).status_code == 400


def test_cannot_chat_about_wishlist_or_sold_listing(buyer, seller, make_listing):
    assert start(buyer, make_listing(seller, library="BUY")).status_code == 400
    sold = make_listing(seller, title="Sold")
    book_services.close_listing(sold, Decimal("1"))
    assert start(buyer, sold).status_code == 400


def test_requires_login(listing):
    assert APIClient().post(URL, {"listing_id": listing.id}, format="json").status_code == 401


# ---------------------------------------------------------------- messages


def test_send_and_read_text_messages(buyer, seller, listing):
    cid = start(buyer, listing).data["id"]
    res = send(buyer, cid, text="Hi! Is Dune still available?")
    assert res.status_code == 201
    assert res.data["kind"] == "TEXT"
    assert res.data["sender"]["display_name"] == "Ben"
    send(seller, cid, text="Yes 🙂")

    data = messages(seller, cid).data
    assert [m["text"] for m in data["results"]] == ["Hi! Is Dune still available?", "Yes 🙂"]
    assert data["has_more"] is False


def test_send_photo(buyer, listing):
    cid = start(buyer, listing).data["id"]
    res = send(buyer, cid, image=photo(), text="Is this the edition?")
    assert res.status_code == 201
    assert res.data["kind"] == "IMAGE"
    assert res.data["image"].startswith("/media/chat/")
    assert res.data["text"] == "Is this the edition?"


def test_empty_message_rejected(buyer, listing):
    cid = start(buyer, listing).data["id"]
    assert send(buyer, cid, text="   ").status_code == 400


def test_non_image_rejected(buyer, listing):
    from django.core.files.uploadedfile import SimpleUploadedFile

    cid = start(buyer, listing).data["id"]
    fake = SimpleUploadedFile("x.png", b"not an image", content_type="image/png")
    assert send(buyer, cid, image=fake).status_code == 400


def test_outsider_cannot_read_or_write(buyer, stranger, listing):
    cid = start(buyer, listing).data["id"]
    assert messages(stranger, cid).status_code == 404
    assert send(stranger, cid, text="hacked").status_code == 404
    assert client_for(stranger).get(f"{URL}{cid}/").status_code == 404


def test_message_history_paging(monkeypatch, buyer, listing):
    monkeypatch.setattr("chat.views.MessageThrottle.rate", "1000/min")
    cid = start(buyer, listing).data["id"]
    for i in range(120):
        send(buyer, cid, text=f"m{i}")
    page1 = messages(buyer, cid).data
    assert [m["text"] for m in page1["results"]][0] == "m70"
    assert page1["results"][-1]["text"] == "m119"
    assert page1["has_more"] is True

    page2 = messages(buyer, cid, before=page1["results"][0]["id"]).data
    assert page2["results"][0]["text"] == "m20" and page2["results"][-1]["text"] == "m69"
    page3 = messages(buyer, cid, before=page2["results"][0]["id"]).data
    assert len(page3["results"]) == 20 and page3["has_more"] is False


# ---------------------------------------------------------------- conversation list


def test_list_ordered_by_latest_activity_with_unread_counts(buyer, seller, make_listing):
    old = start(buyer, make_listing(seller, title="Old")).data["id"]
    new = start(buyer, make_listing(seller, title="New")).data["id"]
    send(buyer, new, text="first")
    send(buyer, old, text="hello?")
    send(buyer, old, text="anyone?")

    chats = client_for(seller).get(URL).data
    assert [c["id"] for c in chats] == [old, new]
    assert chats[0]["unread_count"] == 2
    assert chats[0]["last_message"]["preview"] == "anyone?"
    assert chats[0]["my_role"] == "SELLER"
    # the sender has nothing unread
    assert client_for(buyer).get(URL).data[0]["unread_count"] == 0


def test_opening_chat_marks_it_read(buyer, seller, listing):
    cid = start(buyer, listing).data["id"]
    send(buyer, cid, text="hi")
    assert client_for(seller).get(URL).data[0]["unread_count"] == 1
    messages(seller, cid)
    assert client_for(seller).get(URL).data[0]["unread_count"] == 0


def test_list_query_count_is_constant(buyer, seller, make_listing):
    for i in range(10):
        cid = start(buyer, make_listing(seller, title=f"B{i}")).data["id"]
        send(buyer, cid, text="hi")
    with CaptureQueriesContext(connection) as ctx:
        client_for(seller).get(URL)
    assert len(ctx.captured_queries) <= 8


# ---------------------------------------------------------------- delete chat


def test_delete_hides_chat_only_for_me(buyer, seller, listing):
    cid = start(buyer, listing).data["id"]
    send(buyer, cid, text="old message")
    assert client_for(buyer).delete(f"{URL}{cid}/").status_code == 204

    assert client_for(buyer).get(URL).data == []
    assert len(client_for(seller).get(URL).data) == 1  # seller still has it


def test_new_message_brings_deleted_chat_back_without_old_history(buyer, seller, listing):
    cid = start(buyer, listing).data["id"]
    send(buyer, cid, text="old message")
    client_for(buyer).delete(f"{URL}{cid}/")
    send(seller, cid, text="new message")

    assert [c["id"] for c in client_for(buyer).get(URL).data] == [cid]
    assert [m["text"] for m in messages(buyer, cid).data["results"]] == ["new message"]
    assert [m["text"] for m in messages(seller, cid).data["results"]] == ["old message", "new message"]


def test_chat_survives_listing_deletion(buyer, seller, listing):
    cid = start(buyer, listing).data["id"]
    send(buyer, cid, text="hi")
    listing.delete()
    chat = client_for(buyer).get(f"{URL}{cid}/").data
    assert chat["listing"] is None and chat["my_role"] is None
    assert Message.objects.filter(conversation_id=cid).count() == 1


# ---------------------------------------------------------------- realtime broadcast


def test_sending_broadcasts_to_both_users(buyer, seller, listing, django_capture_on_commit_callbacks, monkeypatch):
    sent = []

    class FakeLayer:
        async def group_send(self, group, event):
            sent.append((group, event))

    monkeypatch.setattr("chat.services.get_channel_layer", lambda: FakeLayer())
    cid = start(buyer, listing).data["id"]
    with django_capture_on_commit_callbacks(execute=True):
        send(buyer, cid, text="live!")

    assert sorted(g for g, _ in sent) == sorted([f"user_{buyer.id}", f"user_{seller.id}"])
    event = sent[0][1]
    assert event["type"] == "chat.message"
    assert event["conversation_id"] == cid
    assert event["message"]["text"] == "live!"


def test_deleted_messages_dont_count_as_unread_or_show_in_the_list(buyer, seller, listing):
    conversation = services.start_conversation(buyer, listing)[0]
    for text in ("one", "two", "secret"):
        services.post_message(conversation, buyer, text=text)
    client_for(seller).delete(f"/api/conversations/{conversation.id}/")
    services.post_message(conversation, buyer, text="four")
    assert client_for(seller).get("/api/conversations/").data[0]["unread_count"] == 1

    # the buyer deletes it too, then presses "Message Sara" again: the chat is back, empty
    client_for(buyer).delete(f"/api/conversations/{conversation.id}/")
    services.start_conversation(buyer, listing)
    chat = client_for(buyer).get("/api/conversations/").data[0]
    assert chat["last_message"] is None and chat["unread_count"] == 0


@pytest.mark.parametrize("before", ["abc", "-1", "9" * 30])
def test_loading_earlier_messages_needs_a_message_id(buyer, listing, before):
    conversation = services.start_conversation(buyer, listing)[0]
    res = client_for(buyer).get(f"/api/conversations/{conversation.id}/messages/", {"before": before})
    assert res.status_code == 400
