"""
Uploaded images (listing photos, chat photos) on Cloudinary, used in production when CLOUDINARY_URL is set.

Why: a free Render web service has no lasting disk — files saved next to the app disappear on every
restart/deploy — so photos must live somewhere else. Cloudinary's free plan needs no credit card and never
bills: past the free credits it only sends warnings.

A small Django Storage on top of Cloudinary's official SDK (the old django-cloudinary-storage package is
unmaintained). Django keeps the same relative name it would use on disk (e.g. "listings/12/photo_ab12cd.jpg");
on Cloudinary that becomes the public id "<folder>/listings/12/photo_ab12cd" and the URL is built from it.

The URL has NO file extension: on Cloudinary an extension asks for a format conversion, so a phone photo named
"IMG_1234.JPG", ".jpeg" or ".heic" produced a broken address. Instead f_auto lets Cloudinary send each browser a
format it can show (and q_auto a sensible quality), whatever was uploaded.
"""

import os
import posixpath
import urllib.request
import uuid

import cloudinary
import cloudinary.uploader
import cloudinary.utils
from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from django.utils.deconstruct import deconstructible

FOLDER = os.environ.get("CLOUDINARY_FOLDER", "bookbazz")


@deconstructible
class CloudinaryMediaStorage(Storage):
    """Images only. Reads CLOUDINARY_URL (cloudinary://<key>:<secret>@<cloud name>) from the environment."""

    def __init__(self, folder: str = FOLDER):
        self.folder = folder.strip("/")

    # ------------------------------------------------------------------ names

    def _public_id(self, name: str) -> str:
        root, _ext = posixpath.splitext(name.replace("\\", "/"))
        return f"{self.folder}/{root}" if self.folder else root

    def get_available_name(self, name, max_length=None):
        # Asking Cloudinary "does this exist?" costs an Admin API call (rate limited on the free plan),
        # so every upload gets a short random suffix instead: names never collide.
        root, ext = posixpath.splitext(name.replace("\\", "/"))
        name = f"{root}_{uuid.uuid4().hex[:8]}{ext}"
        if max_length and len(name) > max_length:
            keep = max_length - len(ext) - 9
            name = f"{root[:keep]}_{uuid.uuid4().hex[:8]}{ext}"
        return name

    # ------------------------------------------------------------------ Storage API

    def _save(self, name, content):
        if hasattr(content, "seek"):
            content.seek(0)
        cloudinary.uploader.upload(
            content,
            public_id=self._public_id(name),
            resource_type="image",
            overwrite=False,
        )
        return name

    def url(self, name):
        url, _options = cloudinary.utils.cloudinary_url(
            self._public_id(name), secure=True, resource_type="image", fetch_format="auto", quality="auto"
        )
        return url

    def delete(self, name):
        if name:
            cloudinary.uploader.destroy(self._public_id(name), resource_type="image", invalidate=True)

    def exists(self, name):
        return False  # see get_available_name

    def _open(self, name, mode="rb"):
        with urllib.request.urlopen(self.url(name), timeout=15) as response:  # noqa: S310 (our own Cloudinary URL)
            return ContentFile(response.read(), name=name)

    def size(self, name):
        return len(self._open(name).read())
