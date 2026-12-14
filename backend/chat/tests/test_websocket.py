"""End-to-end WebSocket tests: real ASGI app, real JWT auth, real channel layer (in-memory)."""

import pytest
from channels.db import database_sync_to_async
from channels.testing import WebsocketCommunicator
from rest_framework_simplejwt.tokens import AccessToken

from chat import services
from config.asgi import application

pytestmark = [pytest.mark.asyncio, pytest.mark.django_db(transaction=True, serialized_rollback=True)]


def connect(token=None):
    path = "/ws/chat/" + (f"?token={token}" if token else "")
    return WebsocketCommunicator(application, path, headers=[(b"origin", b"http://localhost")])


@database_sync_to_async
def token_for(user):
    return str(AccessToken.for_user(user))


@database_sync_to_async
def start_and_send(buyer, listing, text):
    conversation, _ = services.start_conversation(buyer, listing)
    services.post_message(conversation, buyer, text=text)
    return conversation.id


async def test_rejects_connection_without_token():
    ws = connect()
    connected, code = await ws.connect()
    assert not connected and code == 4001


async def test_rejects_bad_token():
    ws = connect("not-a-real-token")
    connected, code = await ws.connect()
    assert not connected and code == 4001


async def test_ping_pong(buyer):
    ws = connect(await token_for(buyer))
    connected, _ = await ws.connect()
    assert connected
    await ws.send_json_to({"type": "ping"})
    assert await ws.receive_json_from() == {"type": "pong"}
    await ws.disconnect()


async def test_both_users_receive_new_message_live(buyer, seller, listing):
    buyer_ws = connect(await token_for(buyer))
    seller_ws = connect(await token_for(seller))
    assert (await buyer_ws.connect())[0] and (await seller_ws.connect())[0]

    cid = await start_and_send(buyer, listing, "Is it available?")

    for ws in (seller_ws, buyer_ws):
        event = await ws.receive_json_from(timeout=2)
        assert event["type"] == "message"
        assert event["conversation_id"] == cid
        assert event["message"]["text"] == "Is it available?"
        assert event["message"]["sender"]["display_name"] == "Ben"

    await buyer_ws.disconnect()
    await seller_ws.disconnect()


async def test_outsider_receives_nothing(buyer, listing, stranger):
    ws = connect(await token_for(stranger))
    assert (await ws.connect())[0]
    await start_and_send(buyer, listing, "private")
    assert await ws.receive_nothing(timeout=0.3)
    await ws.disconnect()
