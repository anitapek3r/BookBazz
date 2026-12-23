"""
Profile pictures. An upload is never stored as it came: it is decoded, cut to a square, made small and written again as a
new JPEG. That proves it really is a photo, and leaves behind everything else in the file, above all where a phone took it.
"""

import io
import logging
import uuid

from django.core.files.base import ContentFile
from django.db import transaction
from PIL import Image, ImageOps

log = logging.getLogger(__name__)

MAX_PICTURE_MB = 5
SIDE = 512  # shown at most 6rem wide: enough for sharp screens
FORMATS = {"JPEG", "MPO", "PNG", "WEBP", "GIF"}
MAX_PIXELS = 50_000_000  # a small file can unpack into an enormous picture and fill the server's memory


def square_photo(upload) -> ContentFile:
    """The middle of the photo as a small square JPEG. Raises ValueError if it isn't a photo we can use."""
    try:
        upload.seek(0)
        with Image.open(upload) as original:
            if original.format not in FORMATS or original.width * original.height > MAX_PIXELS:
                raise ValueError("unsupported image")
            image = ImageOps.exif_transpose(original).convert("RGBA")  # phones write "this side up" next to the photo
    except ValueError:
        raise
    except Exception as e:  # Pillow raises many kinds of errors for broken files
        raise ValueError("broken image") from e
    image = ImageOps.fit(image, (SIDE, SIDE))
    flat = Image.new("RGB", image.size, "white")  # JPEG has no transparency
    flat.paste(image, mask=image.getchannel("A"))
    out = io.BytesIO()
    flat.save(out, "JPEG", quality=88, optimize=True)
    return ContentFile(out.getvalue(), name=f"{uuid.uuid4().hex}.jpg")  # a new address, so no browser shows the old one


def set_picture(user, upload) -> None:
    """Raises ValueError if the upload isn't a photo we can use; the old picture then stays."""
    photo = square_photo(upload)
    old = user.picture.name
    user.picture = photo
    user.save(update_fields=["picture"])
    _delete_file(user, old)


def remove_picture(user) -> None:
    old = user.picture.name
    if old:
        user.picture = ""
        user.save(update_fields=["picture"])
        _delete_file(user, old)


def _delete_file(user, name) -> None:
    storage = user.picture.storage

    def delete():
        try:
            storage.delete(name)
        except Exception:  # the account is already right; a leftover file harms nobody
            log.exception("An old profile picture could not be deleted")

    if name:
        transaction.on_commit(delete)


def picture_url(user) -> str | None:
    """Like all photos: "/media/..." locally (the website adds the server's address), a full address on Cloudinary."""
    return user.picture.url if user.picture else None
