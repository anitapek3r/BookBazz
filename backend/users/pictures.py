"""
Profile pictures: cut to a small square, and written again like every photo (config/photos.py).
"""

import logging

from django.core.files.base import ContentFile
from django.db import transaction
from PIL import ImageOps

from config.photos import as_jpeg, open_photo

log = logging.getLogger(__name__)

MAX_PICTURE_MB = 5
SIDE = 512  # shown at most 6rem wide: enough for sharp screens
FORMATS = {"JPEG", "MPO", "PNG", "WEBP", "GIF"}


def square_photo(upload) -> ContentFile:
    """The middle of the photo as a small square JPEG. Raises ValueError if it isn't a photo we can use."""
    return as_jpeg(ImageOps.fit(open_photo(upload, formats=FORMATS), (SIDE, SIDE)))


def set_picture(user, upload) -> None:
    """Raises ValueError if the upload isn't a photo we can use; the old picture then stays."""
    photo = square_photo(upload)
    old = user.picture.name
    user.picture = photo
    user.save(update_fields=["picture"])
    _delete_file(user, old)


def remove_picture(user, *, by_moderator=False) -> None:
    old = user.picture.name
    if old:
        user.picture = ""
        user.save(update_fields=["picture"])
        _delete_file(user, old, even_reported=by_moderator)


def _delete_file(user, name, *, even_reported=False) -> None:
    from safety.models import Report

    reported = Report.objects.filter(reported_user=user, kind=Report.Kind.USER, status=Report.Status.OPEN)
    if not even_reported and reported.exists():
        return  # a moderator still has to look at it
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
