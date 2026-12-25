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


async def assert_closed_with_4001(ws):
    """Opened first and then closed: a browser only gets to see our code (= "refresh your token") this way."""
    connected, _ = await ws.connect()
    assert connected
    assert await ws.receive_output() == {"type": "websocket.close", "code": 4001}


async def test_rejects_connection_without_token():
    ws = connect()
    await assert_closed_with_4001(ws)


async def test_rejects_bad_token():
    ws = connect("not-a-real-token")
    await assert_closed_with_4001(ws)


async def test_rejects_a_login_from_before_a_new_password(buyer):
    ws = connect(await token_for(buyer))
    buyer.set_password("Another-good-one-7")
    await database_sync_to_async(buyer.save)()
    await assert_closed_with_4001(ws)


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


@database_sync_to_async
def press_trade(buyer, listing):
    from chat import trades

    conversation, _ = services.start_conversation(buyer, listing)
    return trades.start_trade(conversation, buyer).id


async def test_trade_request_arrives_live(buyer, seller, listing):
    ws = connect(await token_for(seller))
    assert (await ws.connect())[0]
    trade_id = await press_trade(buyer, listing)

    events = [await ws.receive_json_from(timeout=2) for _ in range(2)]
    by_type = {e["type"]: e for e in events}
    assert by_type["message"]["message"]["kind"] == "TRADE_REQUEST"
    assert by_type["trade"]["trade"]["id"] == trade_id
    assert by_type["trade"]["trade"]["waiting_for"] == seller.id
    await ws.disconnect()


async def test_a_new_password_closes_the_open_chats(buyer, seller, listing):
    """They checked the login only when they were opened, so another device would go on reading new messages."""
    from users.accounts import change_password

    old_device, someone_else = connect(await token_for(buyer)), connect(await token_for(seller))
    assert (await old_device.connect())[0] and (await someone_else.connect())[0]
    await database_sync_to_async(change_password)(buyer, "Another-good-one-7")
    assert await old_device.receive_output() == {"type": "websocket.close", "code": 4001}
    assert await someone_else.receive_nothing()
    await someone_else.disconnect()
