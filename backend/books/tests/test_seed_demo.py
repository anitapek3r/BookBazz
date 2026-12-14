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
    assert count == 22
    assert all(listing.photos.count() == 1 for listing in Listing.objects.all())  # 1-10 photo rule holds
    call_command("seed_demo")                      # second run does nothing
    assert Listing.objects.count() == count
    call_command("seed_demo", "--reset")           # reset recreates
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
