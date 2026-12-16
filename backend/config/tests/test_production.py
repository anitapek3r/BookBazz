"""Production pieces that can be tested without Render: photo storage on Cloudinary and the WebSocket origin check."""

from unittest import mock
from urllib.parse import urlparse

import cloudinary
import pytest
from django.core.files.base import ContentFile

from config import storage
from config.websocket import FrontendOriginValidator, origin_allowed

# ------------------------------------------------------------------ Cloudinary storage


@pytest.fixture
def cloud(settings):
    with (
        mock.patch("cloudinary.uploader.upload") as upload,
        mock.patch("cloudinary.uploader.destroy") as destroy,
        mock.patch("cloudinary.config", return_value=mock.Mock(cloud_name="demo")),
    ):
        yield mock.Mock(upload=upload, destroy=destroy)


def test_save_uploads_under_the_folder_with_a_unique_name(cloud):
    store = storage.CloudinaryMediaStorage(folder="bookbazz")
    first = store.save("listings/5/cover.jpg", ContentFile(b"img", name="cover.jpg"))
    second = store.save("listings/5/cover.jpg", ContentFile(b"img", name="cover.jpg"))
    assert first != second  # never overwrites: a random suffix each time
    assert first.startswith("listings/5/cover_") and first.endswith(".jpg")
    public_id = cloud.upload.call_args_list[0].kwargs["public_id"]
    assert public_id == "bookbazz/" + first.removesuffix(".jpg")
    assert cloud.upload.call_args_list[0].kwargs["resource_type"] == "image"


@pytest.mark.parametrize(
    "name", ["chat/3/photo_ab12cd34.png", "chat/3/photo_ab12cd34.JPG", "chat/3/photo_ab12cd34.heic"]
)
def test_url_has_no_extension_and_auto_format(name):
    # Real SDK URL builder: the extension of the uploaded file must not end up in the address
    # (on Cloudinary it would ask for a format conversion, and ".JPG" / ".heic" broke the image).
    config = cloudinary.config()
    before = config.cloud_name
    config.cloud_name = "demo"
    try:
        url = storage.CloudinaryMediaStorage(folder="bookbazz").url(name)
    finally:
        config.cloud_name = before
    assert url == "https://res.cloudinary.com/demo/image/upload/f_auto,q_auto/v1/bookbazz/chat/3/photo_ab12cd34"


def test_delete(cloud):
    store = storage.CloudinaryMediaStorage(folder="bookbazz")
    store.delete("chat/3/photo_ab12cd34.png")
    cloud.destroy.assert_called_once_with("bookbazz/chat/3/photo_ab12cd34", resource_type="image", invalidate=True)


def test_long_names_are_cut_to_fit(cloud):
    name = storage.CloudinaryMediaStorage().get_available_name("listings/1/" + "a" * 200 + ".jpg", max_length=100)
    assert len(name) <= 100 and name.endswith(".jpg")


def test_settings_switch_to_cloudinary_only_with_a_url(settings):
    # in tests (no CLOUDINARY_URL) photos stay on the local disk
    assert settings.STORAGES["default"]["BACKEND"] == "django.core.files.storage.FileSystemStorage"


# ------------------------------------------------------------------ WebSocket origin


@pytest.fixture
def prod_like(settings):
    settings.ALLOWED_HOSTS = ["bookbazz-api.onrender.com"]
    settings.CORS_ALLOWED_ORIGINS = ["http://localhost:5173"]
    settings.CORS_ALLOWED_ORIGIN_REGEXES = [r"^https://bookbazz(-[a-z0-9]+)?\.onrender\.com$"]


@pytest.mark.parametrize(
    "origin, allowed",
    [
        ("https://bookbazz.onrender.com", True),  # the frontend site
        ("https://bookbazz-x7k2.onrender.com", True),  # Render added a suffix to the name
        ("https://bookbazz-api.onrender.com", True),  # the API's own host
        ("http://localhost:5173", True),  # listed exactly
        ("https://evil.onrender.com", False),
        ("https://bookbazz.onrender.com.evil.com", False),
        ("http://bookbazz.onrender.com:8080", False),
        ("", False),
        (None, False),
    ],
)
def test_origin_allowed(prod_like, origin, allowed):
    assert origin_allowed(origin) is allowed


def test_validator_needs_an_origin(prod_like):
    validator = FrontendOriginValidator(application=None)
    assert validator.valid_origin(None) is False
    assert validator.valid_origin(urlparse("https://bookbazz.onrender.com")) is True
    assert validator.valid_origin(urlparse("https://evil.onrender.com")) is False
