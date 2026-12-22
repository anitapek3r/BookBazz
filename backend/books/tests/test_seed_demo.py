import shutil
import tempfile

import pytest
from django.core.management import call_command
from django.utils import timezone

from books.demo_books import BOOKS_FOR_SALE, PHOTOS_DIR
from books.management.commands.seed_demo import OLD_DEMO_DETAILS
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
    assert User.objects.filter(email__endswith="@demo.bookbazz.app").count() == 8
    count = Listing.objects.count()
    assert count == 62 + 11 + 8  # for sale + wishlists + Noa's sold/bought history
    # books for sale have real photos; wishlist and history books use an Open Library cover
    on_sale = Listing.objects.filter(library="SELL", status="ACTIVE")
    assert all(listing.photos.exists() and not listing.cover_url for listing in on_sale)
    assert all(
        listing.photos.count() == 0 and listing.cover_url.startswith("https://covers.openlibrary.org/")
        for listing in Listing.objects.exclude(id__in=on_sale)
    )
    assert len({listing.owner_id for listing in on_sale.order_by("-id")[:8]}) == 8  # the Market opens with a mix
    from users.models import PickupCity

    assert PickupCity.objects.count() == 10
    assert dict(User.objects.values_list("display_name", "gender")) == {
        "Noa": "F",
        "Daniel": "M",
        "Maya": "F",
        "Alex": "M",
        "Tamar": "F",
        "Yoav": "M",
        "Shira": "F",
        "Omer": "M",
    }
    User.objects.update(gender="")  # demo readers created before genders existed (the live site)
    call_command("seed_demo")  # second run adds nothing, only fills in missing genders
    assert Listing.objects.count() == count
    assert User.objects.get(display_name="Noa").gender == "F"
    call_command("seed_demo", "--reset")  # reset recreates
    assert Listing.objects.count() == count


@pytest.mark.django_db
def test_old_demo_with_drawn_covers_is_rebuilt_once():
    noa = User.objects.create_user(email="noa@demo.bookbazz.app", password="x-Strong-pass-1", display_name="Noa")
    reader = User.objects.create_user(email="dana@example.com", password="x-Strong-pass-1", display_name="Dana")
    book = {"library": "SELL", "language": "EN", "condition": "GOOD", "price": 35}
    Listing.objects.create(owner=noa, title="The Hobbit", author="Tolkien", details=OLD_DEMO_DETAILS, **book)
    real = Listing.objects.create(owner=reader, title="Emma", author="Jane Austen", **book)
    call_command("seed_demo")
    assert not Listing.objects.filter(details=OLD_DEMO_DETAILS).exists()
    assert Listing.objects.filter(pk=real.pk).exists()  # other people's books are never touched
    ids = set(Listing.objects.values_list("id", flat=True))
    call_command("seed_demo")  # the next start leaves the new demo as it is
    assert set(Listing.objects.values_list("id", flat=True)) == ids


def test_every_demo_photo_is_used_and_exists():
    named = [name for book in BOOKS_FOR_SALE for name in book["photos"]]
    assert len(named) == len(set(named))
    assert set(named) == {path.name for path in PHOTOS_DIR.iterdir()}


@pytest.mark.django_db
def test_demo_data_has_trade_matches():
    call_command("seed_demo")
    noa = User.objects.get(email="noa@demo.bookbazz.app")
    daniel = User.objects.get(email="daniel@demo.bookbazz.app")
    maya = User.objects.get(email="maya@demo.bookbazz.app")
    # Noa sells the Hebrew edition of Sapiens, which Daniel wants in English or Hebrew (the README's TRADE example)
    assert [m.title for m, _ in trades.find_matches(noa, daniel)] == ["קיצור תולדות האנושות"]
    # Daniel's Throne of Glass box contains Crown of Midnight, on Maya's wishlist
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
    assert noa_daniel.selected_listing.title == "קיצור תולדות האנושות"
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


def demo_chats():
    from chat.models import Conversation

    return Conversation.objects.filter(participants__user__email__endswith="@demo.bookbazz.app").distinct()


@pytest.mark.django_db
def test_used_demo_chats_are_made_again_when_the_site_starts():
    from chat import services
    from chat.models import Message, TradeRequest

    call_command("seed_demo")
    noa = User.objects.get(email="noa@demo.bookbazz.app")
    reader = User.objects.create_user(email="dana@example.com", password="x-Strong-pass-1", display_name="Dana")
    noas_book = Listing.objects.filter(owner=noa, status="ACTIVE", library="SELL").first()
    with_dana, _ = services.start_conversation(reader, noas_book)
    services.post_message(with_dana, reader, text="Hi Noa")

    first = set(demo_chats().values_list("pk", flat=True))
    call_command("seed_demo")
    assert set(demo_chats().values_list("pk", flat=True)) == first  # nobody used them: left as they are

    waiting = TradeRequest.objects.get(buyer=noa, status="AWAITING_BUYER")
    services.post_message(waiting.conversation, noa, text="a visitor was here")
    trades.confirm(waiting, noa, approve=True)
    call_command("seed_demo")
    assert not Message.objects.filter(text="a visitor was here").exists()
    assert TradeRequest.objects.filter(buyer=noa, status="AWAITING_BUYER").count() == 1  # Noa can answer it again
    assert demo_chats().count() == 5 and demo_chats().filter(pk=with_dana.pk).exists()  # a real person's chat stays

    TradeRequest.objects.get(buyer=noa).conversation.participants.filter(user=noa).update(
        hidden=True, cleared_at=timezone.now()
    )
    call_command("seed_demo")  # "Delete chat"
    assert not demo_chats().filter(participants__hidden=True).exists()


@pytest.mark.django_db
def test_the_site_starts_when_a_sample_book_is_gone():
    from chat import services

    call_command("seed_demo")
    chat = demo_chats().first()
    services.post_message(chat, chat.participants.first().user, text="used")
    Listing.objects.filter(title="A Little Life").delete()
    call_command("seed_demo")
    assert demo_chats().count() == 4  # as they were, not half of them
