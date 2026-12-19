import shutil
import tempfile

import pytest
from django.core.management import call_command

from books.models import Listing
from chat import trades
from users.models import User


@pytest.fixture(autouse=True)
def temp_media(settings):
    media = tempfile.mkdtemp()
    settings.MEDIA_ROOT = media
    yield
    shutil.rmtree(media, ignore_errors=True)


@pytest.mark.django_db
def test_seed_demo_creates_readers_and_listings_once():
    call_command("seed_demo")
    assert User.objects.filter(email__endswith="@demo.bookbazz.app").count() == 4
    count = Listing.objects.count()
    assert count == 22 + 8  # market/wishlist books + Noa's sold/bought history
    # books for sale have their photo; wishlist books use an Open Library cover instead
    assert all(listing.photos.count() == 1 for listing in Listing.objects.filter(library="SELL"))
    assert all(
        listing.photos.count() == 0 and listing.cover_url.startswith("https://covers.openlibrary.org/")
        for listing in Listing.objects.filter(library="BUY")
    )
    from users.models import PickupCity

    assert PickupCity.objects.count() == 6
    assert dict(User.objects.values_list("display_name", "gender")) == {
        "Noa": "F",
        "Daniel": "M",
        "Maya": "F",
        "Alex": "M",
    }
    User.objects.update(gender="")  # demo readers created before genders existed (the live site)
    call_command("seed_demo")  # second run adds nothing, only fills in missing genders
    assert Listing.objects.count() == count
    assert User.objects.get(display_name="Noa").gender == "F"
    call_command("seed_demo", "--reset")  # reset recreates
    assert Listing.objects.count() == count


@pytest.mark.django_db
def test_demo_data_has_trade_matches():
    call_command("seed_demo")
    noa = User.objects.get(email="noa@demo.bookbazz.app")
    daniel = User.objects.get(email="daniel@demo.bookbazz.app")
    maya = User.objects.get(email="maya@demo.bookbazz.app")
    # Daniel sells Sapiens, which is on Noa's wishlist (the README's TRADE example)
    assert [m.title for m, _ in trades.find_matches(daniel, noa)] == ["Sapiens"]
    # Daniel's Lord of the Rings bundle contains The Two Towers, on Maya's wishlist
    matches = trades.find_matches(daniel, maya)
    assert any(d["in_bundle"] for _, d in matches)


@pytest.mark.django_db
def test_demo_chats_wait_at_different_trade_steps():
    from chat.models import Conversation, TradeRequest

    call_command("seed_demo")
    assert Conversation.objects.count() == 4
    states = {(t.buyer.display_name, t.seller.display_name): t for t in TradeRequest.objects.all()}
    noa_daniel = states[("Noa", "Daniel")]
    assert noa_daniel.status == TradeRequest.Status.AWAITING_BUYER
    assert noa_daniel.selected_listing.title == "Dune"
    assert states[("Daniel", "Maya")].status == TradeRequest.Status.MATCHING
    assert states[("Alex", "Maya")].status == TradeRequest.Status.PENDING
    # a demo trade can be finished by a visitor: Noa approves
    trades.confirm(noa_daniel, User.objects.get(email="noa@demo.bookbazz.app"), approve=True)
    noa_daniel.refresh_from_db()
    assert noa_daniel.status == TradeRequest.Status.CONFIRMED
    # trades never change a listing's status (Sold/Bought is manual)
    noa_daniel.refresh_from_db()
    assert noa_daniel.seller_listing.status == Listing.Status.ACTIVE
    assert noa_daniel.selected_listing.status == Listing.Status.ACTIVE


@pytest.mark.django_db
def test_demo_history_fills_explore_my_stats():
    from books import services

    call_command("seed_demo")
    noa = User.objects.get(email="noa@demo.bookbazz.app")
    insights = services.user_insights(noa)
    assert insights["books_bought"] == 7 and insights["books_sold"] == 5  # bundles count their books
    assert insights["genres_bought"][0] == {"genre": "Fantasy", "books": 4}


@pytest.mark.django_db
def test_auto_seed_only_on_the_demo_site(settings):
    """The server's start command runs `seed_demo --auto`: demo readers on the demo site, none on the real site."""
    settings.DEMO_MODE = False
    call_command("seed_demo", "--auto")
    assert not User.objects.exists() and not Listing.objects.exists()
    settings.DEMO_MODE = True
    call_command("seed_demo", "--auto")
    assert User.objects.filter(email__endswith="@demo.bookbazz.app").count() == 4
