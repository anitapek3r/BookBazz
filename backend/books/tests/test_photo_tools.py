"""Choosing the cover, turning and replacing photos of a listing (/api/listings/<id>/photos/<photo_id>/...)."""

import io

import pytest
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image, ImageCms
from rest_framework.test import APIClient

from books.models import Listing, ListingPhoto
from users.models import User

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def temp_media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def dana():
    return User.objects.create_user(email="dana@example.com", password="x-Strong-pass-1", display_name="Dana")


@pytest.fixture
def listing(dana):
    return Listing.objects.create(
        owner=dana, library="SELL", title="Dune", author="Frank Herbert", condition="GOOD", language="EN", price=30
    )


def client(user):
    api = APIClient()
    api.force_authenticate(user)
    return api


def add_photo(listing, position, image_format="JPEG", exif=None):
    """20 x 10: red on the left, blue on the right."""
    image = Image.new("RGB", (20, 10), "red")
    image.paste("blue", (10, 0, 20, 10))
    buffer = io.BytesIO()
    image.save(buffer, image_format, **({"exif": exif} if exif else {}))
    return ListingPhoto.objects.create(
        listing=listing, position=position, image=ContentFile(buffer.getvalue(), name=f"p.{image_format.lower()}")
    )


def url(photo, action):
    return f"/api/listings/{photo.listing_id}/photos/{photo.id}/{action}/"


def test_make_cover_moves_the_photo_first(dana, listing):
    a, b, c = (add_photo(listing, i) for i in range(3))
    res = client(dana).post(url(c, "cover"))
    assert res.status_code == 200
    assert [p["id"] for p in res.data] == [c.id, a.id, b.id]
    assert [p["id"] for p in client(dana).get(f"/api/listings/{listing.id}/").data["photos"]] == [c.id, a.id, b.id]
    listing.refresh_from_db()
    assert listing.cover_image() == ListingPhoto.objects.get(pk=c.pk).image.url


@pytest.mark.parametrize("image_format", ["JPEG", "PNG"])
def test_rotate_turns_a_quarter_to_the_right(dana, listing, image_format):
    photo = add_photo(listing, 0, image_format)
    old_name, storage = photo.image.name, photo.image.storage
    res = client(dana).post(url(photo, "rotate"))
    assert res.status_code == 200 and res.data["id"] == photo.id
    photo.refresh_from_db()
    assert photo.image.name != old_name  # a new address, so the browser doesn't show the old picture
    assert not storage.exists(old_name)
    with Image.open(photo.image) as turned:
        assert turned.size == (10, 20) and turned.format == image_format
        red, _green, blue = turned.convert("RGB").getpixel((5, 2))
        assert red > 200 and blue < 60  # the left side is now on top


def test_rotate_keeps_the_colours_of_the_photo(dana, listing):
    profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    out = io.BytesIO()
    Image.new("RGB", (60, 30), "red").save(out, "JPEG", icc_profile=profile)
    photo = ListingPhoto.objects.create(listing=listing, image=ContentFile(out.getvalue(), name="phone.jpg"))
    client(dana).post(url(photo, "rotate"))
    photo.refresh_from_db()
    with Image.open(photo.image) as turned:
        assert turned.info.get("icc_profile") == profile


def test_rotate_starts_from_what_the_browser_shows(dana, listing):
    exif = Image.Exif()
    exif[0x0112] = 6  # phone photo: "turn me to the right", so it's shown as 10 x 20
    photo = add_photo(listing, 0, exif=exif)
    client(dana).post(url(photo, "rotate"))
    photo.refresh_from_db()
    with Image.open(photo.image) as turned:
        assert turned.size == (20, 10) and turned.getexif().get(0x0112, 1) == 1


def test_replace_keeps_the_place_and_checks_the_file(dana, listing):
    first, second = (add_photo(listing, i) for i in range(2))
    old_name, storage = first.image.name, first.image.storage
    buffer = io.BytesIO()
    Image.new("RGB", (30, 40), "white").save(buffer, "JPEG")
    address = f"/api/listings/{listing.id}/photos/{first.id}/"
    new = SimpleUploadedFile("book.jpg", buffer.getvalue(), content_type="image/jpeg")
    res = client(dana).patch(address, {"image": new}, format="multipart")
    assert res.status_code == 200 and res.data["id"] == first.id
    first.refresh_from_db()
    assert (first.image.width, first.image.height) == (30, 40)
    assert first.image.name != old_name and not storage.exists(old_name)
    assert list(listing.photos.all()) == [first, second]  # still the cover

    fake = SimpleUploadedFile("book.jpg", b"not a photo", content_type="image/jpeg")
    assert client(dana).patch(address, {"image": fake}, format="multipart").status_code == 400
    other = User.objects.create_user(email="omer@example.com", password="x-Strong-pass-1", display_name="Omer")
    assert client(other).patch(address, {"image": fake}, format="multipart").status_code == 403


@pytest.mark.parametrize("action", ["cover", "rotate"])
def test_only_the_owner_and_only_this_listings_photos(dana, listing, action):
    photo = add_photo(listing, 0)
    other = User.objects.create_user(email="omer@example.com", password="x-Strong-pass-1", display_name="Omer")
    assert client(other).post(url(photo, action)).status_code == 403
    assert APIClient().post(url(photo, action)).status_code == 401
    second = Listing.objects.create(
        owner=dana, library="SELL", title="Emma", author="Jane Austen", condition="GOOD", language="EN", price=30
    )
    assert client(dana).post(f"/api/listings/{second.id}/photos/{photo.id}/{action}/").status_code == 404
