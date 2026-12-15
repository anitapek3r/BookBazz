import io
import shutil
import tempfile
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from rest_framework.test import APIClient

from books.models import Genre, Listing

User = get_user_model()


@pytest.fixture(autouse=True)
def temp_media(settings):
    media = tempfile.mkdtemp()
    settings.MEDIA_ROOT = media
    yield
    shutil.rmtree(media, ignore_errors=True)


@pytest.fixture
def seller(db):
    return User.objects.create_user(email="seller@example.com", password="x-Strong-pass-1", display_name="Sara")


@pytest.fixture
def buyer(db):
    return User.objects.create_user(email="buyer@example.com", password="x-Strong-pass-1", display_name="Ben")


@pytest.fixture
def stranger(db):
    return User.objects.create_user(email="x@example.com", password="x-Strong-pass-1", display_name="Xena")


def client_for(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture
def make_listing():
    def make(owner, title="Dune", library="SELL"):
        listing = Listing.objects.create(
            owner=owner,
            library=library,
            title=title,
            author="Frank Herbert",
            condition="GOOD",
            language="EN",
            price=Decimal("40"),
        )
        listing.genres.set(Genre.objects.filter(name="Science Fiction"))
        return listing

    return make


@pytest.fixture
def listing(seller, make_listing):
    return make_listing(seller)


def photo(name="pic.png"):
    buf = io.BytesIO()
    Image.new("RGB", (8, 8), "green").save(buf, format="PNG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/png")
