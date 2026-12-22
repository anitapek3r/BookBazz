"""
TRADE workflow (CLAUDE.md section 6). Cast:
  Sara (seller) sells "Dune"; her wishlist has "The Hobbit" and "Emma".
  Ben (buyer) sells "The Hobbit", "Emma" and "Ulysses" (not wanted by Sara).
"""

from decimal import Decimal

import pytest

from books import services as book_services
from chat import services as chat_services
from chat import trades
from chat.models import Message, TradeRequest

from .conftest import client_for


@pytest.fixture
def setup(buyer, seller, listing, make_listing):
    make_listing(seller, "The Hobbit", library="BUY")
    make_listing(seller, "  EMMA ", library="BUY")  # different case/spaces still match
    hobbit = make_listing(buyer, "the   hobbit")
    emma = make_listing(buyer, "Emma")
    make_listing(buyer, "Ulysses")  # Sara doesn't want it
    conversation, _ = chat_services.start_conversation(buyer, listing)
    return {"conversation": conversation, "hobbit": hobbit, "emma": emma}


def post(user, path, data=None):
    return client_for(user).post(path, data or {}, format="json")


def start(user, conversation):
    return post(user, f"/api/conversations/{conversation.id}/trade/")


def last_message(conversation):
    return Message.objects.filter(conversation=conversation).order_by("-id").first()


# ---------------------------------------------------------------- matching


def test_normalize_title():
    assert trades.normalize_title("  The   HOBBIT ") == "thehobbit"
    # symbols and accents don't stop a match
    assert trades.normalize_title("Harry Potter and the Sorcerer's Stone") == trades.normalize_title(
        "harry potter and the sorcerers stone"
    )
    assert trades.normalize_title("Cien años de soledad") == trades.normalize_title("Cien Anos de Soledad")


def test_find_matches_buyer_selling_vs_seller_wishlist(setup, buyer, seller):
    titles = sorted(m.title for m, _ in trades.find_matches(buyer, seller))
    assert titles == ["Emma", "the   hobbit"]


def test_matching_ignores_closed_listings(setup, buyer, seller):
    book_services.close_listing(setup["emma"], Decimal("5"))
    assert [m.title for m, _ in trades.find_matches(buyer, seller)] == ["the   hobbit"]


def test_bundle_only_matches_bundle(buyer, seller, make_listing):
    from books.models import BundleItem

    wish = make_listing(seller, "Harry Potter", library="BUY")
    wish.is_bundle = True
    wish.save()
    single = make_listing(buyer, "Harry Potter")  # a single book, not the series
    assert trades.find_matches(buyer, seller) == []
    single.is_bundle = True
    single.save()
    BundleItem.objects.create(listing=single, title="Book 1")
    assert trades.find_matches(buyer, seller) == [(single, {"in_bundle": False, "matched_titles": ["Harry Potter"]})]


@pytest.fixture
def lotr_bundle(buyer, make_listing):
    """Ben sells the Lord of the Rings as a bundle (can't be split)."""
    from books.models import BundleItem

    bundle = make_listing(buyer, "The Lord of the Rings")
    bundle.is_bundle = True
    bundle.save()
    for i, t in enumerate(["The Fellowship of the Ring", "The  two towers", "The Return of the King"]):
        BundleItem.objects.create(listing=bundle, title=t, position=i)
    return bundle


def test_wished_book_found_inside_a_bundle(buyer, seller, make_listing, lotr_bundle):
    make_listing(seller, "The Two Towers", library="BUY")  # Sara wants ONE book of the series
    assert trades.find_matches(buyer, seller) == [
        (lotr_bundle, {"in_bundle": True, "matched_titles": ["The  two towers"]})
    ]


def test_several_wished_books_in_one_bundle_listed_once(buyer, seller, make_listing, lotr_bundle):
    make_listing(seller, "The Two Towers", library="BUY")
    make_listing(seller, "The Return of the King", library="BUY")
    matches = trades.find_matches(buyer, seller)
    assert len(matches) == 1
    assert matches[0][1]["matched_titles"] == ["The  two towers", "The Return of the King"]


def test_bundle_match_flow_says_found_in_bundle(buyer, seller, listing, make_listing, lotr_bundle):
    make_listing(seller, "The Two Towers", library="BUY")
    conversation, _ = chat_services.start_conversation(buyer, listing)
    tid = start(buyer, conversation).data["id"]

    res = post(seller, f"/api/trades/{tid}/respond/", {"accept": True})
    assert res.data["matches"][0]["in_bundle"] is True
    assert res.data["matches"][0]["matched_titles"] == ["The  two towers"]
    msg = last_message(conversation)
    assert "match found in a bundle" in msg.text
    assert "“The Lord of the Rings” (bundle) — contains “The  two towers”" in msg.text
    assert msg.payload["matches"][0]["in_bundle"] is True

    res = post(seller, f"/api/trades/{tid}/select/", {"listing_id": lotr_bundle.id})
    assert res.data["selected_listing"]["in_bundle"] is True
    assert "(bundle) — contains" in last_message(conversation).text


# ---------------------------------------------------------------- step 1: request


def test_buyer_starts_trade(setup, buyer, seller):
    res = start(buyer, setup["conversation"])
    assert res.status_code == 201, res.data
    assert res.data["status"] == "PENDING"
    assert res.data["waiting_for"] == seller.id
    msg = last_message(setup["conversation"])
    assert msg.kind == "TRADE_REQUEST" and msg.sender == buyer
    assert msg.payload == {
        "trade_id": res.data["id"],
        "recipient_id": seller.id,
        # the browser writes the sentence in the reader's language from this
        "event": "request",
        "values": {"name": "Ben", "gender": "", "title": "Dune"},
    }


def test_seller_can_also_start_trade(setup, buyer, seller):
    res = start(seller, setup["conversation"])
    assert res.status_code == 201
    assert res.data["waiting_for"] == buyer.id
    assert res.data["buyer"]["id"] == buyer.id and res.data["seller"]["id"] == seller.id


def test_only_one_open_trade_per_chat(setup, buyer, seller):
    start(buyer, setup["conversation"])
    assert start(seller, setup["conversation"]).status_code == 400


def test_outsider_cannot_start_trade(setup, stranger):
    assert start(stranger, setup["conversation"]).status_code == 404


def test_no_trade_when_listing_deleted_or_sold(setup, buyer, listing):
    book_services.close_listing(listing, Decimal("1"))
    assert start(buyer, setup["conversation"]).status_code == 400
    listing.delete()
    assert start(buyer, setup["conversation"]).status_code == 400


def test_active_trade_shown_on_conversation(setup, buyer):
    trade_id = start(buyer, setup["conversation"]).data["id"]
    chat = client_for(buyer).get(f"/api/conversations/{setup['conversation'].id}/").data
    assert chat["active_trade"]["id"] == trade_id
    assert client_for(buyer).get("/api/conversations/").data[0]["active_trade"]["status"] == "PENDING"


# ---------------------------------------------------------------- step 2: response


def test_recipient_says_no(setup, buyer, seller):
    tid = start(buyer, setup["conversation"]).data["id"]
    res = post(seller, f"/api/trades/{tid}/respond/", {"accept": False})
    assert res.status_code == 200
    assert res.data["status"] == "DECLINED" and res.data["is_open"] is False
    msg = last_message(setup["conversation"])
    assert msg.kind == "SYSTEM" and msg.text == "Sara declined the trade request."


def test_recipient_says_yes_and_matches_are_posted(setup, buyer, seller):
    tid = start(buyer, setup["conversation"]).data["id"]
    res = post(seller, f"/api/trades/{tid}/respond/", {"accept": True})
    assert res.data["status"] == "MATCHING"
    assert res.data["waiting_for"] == seller.id
    assert sorted(m["title"] for m in res.data["matches"]) == ["Emma", "the   hobbit"]
    msg = last_message(setup["conversation"])
    assert msg.kind == "TRADE_MATCHES"
    assert len(msg.payload["matches"]) == 2
    assert "2 matches found:" in msg.text and "bundle" not in msg.text
    assert all(m["in_bundle"] is False for m in res.data["matches"])


def test_yes_with_no_matches_cancels(buyer, seller, listing):
    conversation, _ = chat_services.start_conversation(buyer, listing)
    tid = start(buyer, conversation).data["id"]
    res = post(seller, f"/api/trades/{tid}/respond/", {"accept": True})
    assert res.data["status"] == "CANCELLED"
    assert last_message(conversation).text.startswith("No matching books found")


def test_initiator_cannot_answer_own_request(setup, buyer):
    tid = start(buyer, setup["conversation"]).data["id"]
    assert post(buyer, f"/api/trades/{tid}/respond/", {"accept": True}).status_code == 403


def test_respond_requires_accept_field(setup, buyer, seller):
    tid = start(buyer, setup["conversation"]).data["id"]
    assert post(seller, f"/api/trades/{tid}/respond/", {}).status_code == 400


def test_cannot_answer_twice(setup, buyer, seller):
    tid = start(buyer, setup["conversation"]).data["id"]
    post(seller, f"/api/trades/{tid}/respond/", {"accept": False})
    assert post(seller, f"/api/trades/{tid}/respond/", {"accept": True}).status_code == 400


# ---------------------------------------------------------------- step 3: selection


@pytest.fixture
def matching(setup, buyer, seller):
    tid = start(buyer, setup["conversation"]).data["id"]
    post(seller, f"/api/trades/{tid}/respond/", {"accept": True})
    return tid


def test_seller_selects_a_matched_book(setup, matching, buyer, seller):
    res = post(seller, f"/api/trades/{matching}/select/", {"listing_id": setup["emma"].id})
    assert res.status_code == 200
    assert res.data["status"] == "AWAITING_BUYER"
    assert res.data["waiting_for"] == buyer.id
    assert res.data["selected_listing"]["title"] == "Emma"
    msg = last_message(setup["conversation"])
    assert msg.kind == "TRADE_SELECTION" and msg.sender == seller
    assert msg.payload["listing"]["id"] == setup["emma"].id


def test_buyer_cannot_select(setup, matching, buyer):
    assert post(buyer, f"/api/trades/{matching}/select/", {"listing_id": setup["emma"].id}).status_code == 403


def test_cannot_select_unmatched_book(setup, matching, seller, buyer, make_listing):
    other = make_listing(buyer, "Ulysses 2")
    assert post(seller, f"/api/trades/{matching}/select/", {"listing_id": other.id}).status_code == 400


def test_cannot_select_book_sold_meanwhile(setup, matching, seller):
    book_services.close_listing(setup["emma"], Decimal("5"))
    assert post(seller, f"/api/trades/{matching}/select/", {"listing_id": setup["emma"].id}).status_code == 400


def test_cannot_select_before_yes(setup, buyer, seller):
    tid = start(buyer, setup["conversation"]).data["id"]
    assert post(seller, f"/api/trades/{tid}/select/", {"listing_id": setup["emma"].id}).status_code == 400


# ---------------------------------------------------------------- step 4: confirmation


@pytest.fixture
def awaiting(setup, matching, seller):
    post(seller, f"/api/trades/{matching}/select/", {"listing_id": setup["hobbit"].id})
    return matching


def test_buyer_approves_trade(setup, awaiting, buyer, listing):
    res = post(buyer, f"/api/trades/{awaiting}/confirm/", {"approve": True})
    assert res.status_code == 200
    assert res.data["status"] == "CONFIRMED" and res.data["waiting_for"] is None
    msg = last_message(setup["conversation"])
    assert msg.kind == "TRADE_CONFIRMED"
    assert msg.payload["seller_gives"]["title"] == "Dune"
    assert msg.payload["buyer_gives"]["title"] == "the   hobbit"
    # Sold/Bought stays manual: no listing changed status
    listing.refresh_from_db()
    setup["hobbit"].refresh_from_db()
    assert listing.status == "ACTIVE" and setup["hobbit"].status == "ACTIVE"


def test_buyer_rejects_trade(setup, awaiting, buyer):
    res = post(buyer, f"/api/trades/{awaiting}/confirm/", {"approve": False})
    assert res.data["status"] == "REJECTED"
    assert last_message(setup["conversation"]).text == "Ben rejected the trade."


def test_seller_cannot_confirm(setup, awaiting, seller):
    assert post(seller, f"/api/trades/{awaiting}/confirm/", {"approve": True}).status_code == 403


def test_new_trade_allowed_after_finish(setup, awaiting, buyer, seller):
    post(buyer, f"/api/trades/{awaiting}/confirm/", {"approve": False})
    assert start(seller, setup["conversation"]).status_code == 201


# ---------------------------------------------------------------- cancel


def test_either_side_can_cancel_open_trade(setup, matching, buyer):
    res = post(buyer, f"/api/trades/{matching}/cancel/")
    assert res.data["status"] == "CANCELLED"
    assert last_message(setup["conversation"]).text == "Ben cancelled the trade request."
    assert post(buyer, f"/api/trades/{matching}/cancel/").status_code == 400  # already finished


def test_outsider_cannot_touch_trade(setup, matching, stranger):
    assert post(stranger, f"/api/trades/{matching}/cancel/").status_code == 404
    assert client_for(stranger).get(f"/api/trades/{matching}/").status_code == 404


# ---------------------------------------------------------------- list & live updates


def test_list_my_trades(setup, matching, buyer, stranger):
    assert [t["id"] for t in client_for(buyer).get("/api/trades/", {"open": "true"}).data] == [matching]
    assert client_for(stranger).get("/api/trades/").data == []


def test_every_transition_is_broadcast_live(setup, buyer, seller, monkeypatch, django_capture_on_commit_callbacks):
    events = []

    class FakeLayer:
        async def group_send(self, group, event):
            events.append((group, event["type"], event.get("trade", {}).get("status")))

    monkeypatch.setattr("chat.services.get_channel_layer", lambda: FakeLayer())
    monkeypatch.setattr("chat.trades.get_channel_layer", lambda: FakeLayer())
    with django_capture_on_commit_callbacks(execute=True):
        tid = start(buyer, setup["conversation"]).data["id"]
    with django_capture_on_commit_callbacks(execute=True):
        post(seller, f"/api/trades/{tid}/respond/", {"accept": True})

    trade_events = [(g, s) for g, t, s in events if t == "chat.trade"]
    assert (f"user_{buyer.id}", "PENDING") in trade_events and (f"user_{seller.id}", "PENDING") in trade_events
    assert (f"user_{seller.id}", "MATCHING") in trade_events
    assert sum(1 for _, t, _ in events if t == "chat.message") == 4  # request + matches, to both users


def test_full_happy_path_in_services(setup, buyer, seller):
    """The whole flow from the spec, straight through the service layer."""
    trade = trades.start_trade(setup["conversation"], seller)  # seller presses TRADE
    trade = trades.respond(trade, buyer, accept=True)  # buyer says Yes
    assert trade.status == TradeRequest.Status.MATCHING
    trade = trades.select_book(trade, seller, setup["emma"].id)  # seller picks Emma
    trade = trades.confirm(trade, buyer, approve=True)  # buyer approves
    assert trade.status == TradeRequest.Status.CONFIRMED
    kinds = list(Message.objects.filter(conversation=setup["conversation"]).values_list("kind", flat=True))
    assert kinds == ["TRADE_REQUEST", "TRADE_MATCHES", "TRADE_SELECTION", "TRADE_CONFIRMED"]


def test_own_trade_steps_are_not_unread_for_the_actor(setup, buyer, seller):
    """System messages from my own move (e.g. answering Yes) must not show as unread for me."""
    tid = start(buyer, setup["conversation"]).data["id"]
    client_for(seller).get(f"/api/conversations/{setup['conversation'].id}/messages/")  # seller reads the request
    post(seller, f"/api/trades/{tid}/respond/", {"accept": True})  # -> TRADE_MATCHES message
    seller_chat = client_for(seller).get("/api/conversations/").data[0]
    buyer_chat = client_for(buyer).get("/api/conversations/").data[0]
    assert seller_chat["unread_count"] == 0  # Noa answered herself
    assert buyer_chat["unread_count"] == 1  # the matches message is new for the buyer


def test_every_trade_note_carries_an_event_for_translation(setup, buyer, seller):
    """Each trade step stores what happened (event + names/titles), so each reader sees it in their own language;
    `gender` is that of {name}, for the Hebrew verb form."""
    buyer.gender, seller.gender = "M", "F"
    buyer.save()
    seller.save()
    conversation = setup["conversation"]
    trade_id = start(buyer, conversation).data["id"]
    post(seller, f"/api/trades/{trade_id}/respond/", {"accept": True})
    post(seller, f"/api/trades/{trade_id}/select/", {"listing_id": setup["emma"].id})
    post(buyer, f"/api/trades/{trade_id}/confirm/", {"approve": True})
    trade2 = start(seller, conversation).data["id"]
    post(seller, f"/api/trades/{trade2}/cancel/")
    events = [
        (m.payload["event"], m.payload["values"])
        for m in Message.objects.filter(conversation=conversation).order_by("id")
        if m.payload and "event" in m.payload
    ]
    assert events == [
        ("request", {"name": "Ben", "gender": "M", "title": "Dune"}),
        ("matches", {"name": "Sara", "gender": "F", "seller": "Sara", "count": 2}),
        ("selection", {"name": "Sara", "gender": "F", "buyer": "Ben", "title": "Emma"}),
        ("confirmed", {"seller": "Sara", "buyer": "Ben"}),
        ("request", {"name": "Sara", "gender": "F", "title": "Dune"}),
        ("cancelled", {"name": "Sara", "gender": "F"}),
    ]


# ---------------------------------------------------------------- a book is sold or deleted in the middle


def sell(listing):
    listing.refresh_from_db()
    book_services.close_listing(listing, Decimal("30"))


def waiting_for_the_buyer(setup, buyer, seller):
    trade_id = start(buyer, setup["conversation"]).data["id"]
    post(seller, f"/api/trades/{trade_id}/respond/", {"accept": True})
    assert post(seller, f"/api/trades/{trade_id}/select/", {"listing_id": setup["hobbit"].id}).status_code == 200
    return trade_id


@pytest.mark.parametrize("whose", ["seller", "buyer"])
def test_cant_agree_on_a_book_that_was_sold_meanwhile(setup, buyer, seller, listing, whose):
    trade_id = waiting_for_the_buyer(setup, buyer, seller)
    sell(listing if whose == "seller" else setup["hobbit"])
    res = post(buyer, f"/api/trades/{trade_id}/confirm/", {"approve": True})
    assert res.status_code == 400 and "no longer for sale" in str(res.data)
    assert TradeRequest.objects.get(pk=trade_id).status == "AWAITING_BUYER"
    assert post(buyer, f"/api/trades/{trade_id}/confirm/", {"approve": False}).data["status"] == "REJECTED"


def test_cant_agree_on_a_deleted_book(setup, buyer, seller):
    trade_id = waiting_for_the_buyer(setup, buyer, seller)
    setup["hobbit"].delete()
    assert post(buyer, f"/api/trades/{trade_id}/confirm/", {"approve": True}).status_code == 400
    assert post(seller, f"/api/trades/{trade_id}/cancel/").status_code == 200


def test_cant_accept_or_choose_after_the_sellers_book_was_sold(setup, buyer, seller, listing):
    trade_id = start(buyer, setup["conversation"]).data["id"]
    sell(listing)
    assert post(seller, f"/api/trades/{trade_id}/respond/", {"accept": True}).status_code == 400
    book_services.reopen_listing(listing)
    assert post(seller, f"/api/trades/{trade_id}/respond/", {"accept": True}).data["status"] == "MATCHING"
    sell(listing)
    assert post(seller, f"/api/trades/{trade_id}/select/", {"listing_id": setup["hobbit"].id}).status_code == 400
