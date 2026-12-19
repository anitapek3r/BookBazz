"""
Uploaded photos are never stored as they came: each one is decoded and written again as a new JPEG. That proves it
really is a photo, and leaves behind everything else in the file, above all where a phone took it (EXIF GPS).
"""

import io
import uuid

from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils.translation import gettext as _
from PIL import Image, ImageOps
from rest_framework import serializers

FORMATS = {"JPEG", "MPO", "PNG", "WEBP", "GIF"}
MAX_PIXELS = 50_000_000  # a small file can unpack into an enormous picture and fill the server's memory
MAX_SIDE = 2000


def clean_photo(upload) -> SimpleUploadedFile:
    """Raises ValueError if it isn't a photo we accept."""
    upload.seek(0)
    try:
        with Image.open(upload) as image:
            if image.format not in FORMATS or image.width * image.height > MAX_PIXELS:
                raise ValueError("unsupported image")
            image.draft("RGB", (MAX_SIDE, MAX_SIDE))  # JPEG only: decode large photos at a smaller size
            profile = image.info.get("icc_profile")
            image = ImageOps.exif_transpose(image)  # phones store the rotation in EXIF, which we throw away
            image.thumbnail((MAX_SIDE, MAX_SIDE))
            if image.mode not in ("RGB", "L", "CMYK"):
                see_through = image.convert("RGBA")
                image = Image.new("RGB", image.size, "white")
                image.paste(see_through, mask=see_through.getchannel("A"))
            elif image.mode == "CMYK":
                image, profile = image.convert("RGB"), None
    except ValueError:
        raise
    except Exception as e:  # Pillow raises many kinds of errors for broken files
        raise ValueError("broken image") from e
    image.info = {}  # comments would be copied into the new file
    out = io.BytesIO()
    image.save(out, "JPEG", quality=88, optimize=True, icc_profile=profile if image.mode == "RGB" else None)
    return SimpleUploadedFile(f"{uuid.uuid4().hex}.jpg", out.getvalue(), content_type="image/jpeg")


class PhotoField(serializers.ImageField):
    """An uploaded photo, at most `max_mb`, replaced by its cleaned copy."""

    def __init__(self, *, max_mb, **kwargs):
        self.max_mb = max_mb
        super().__init__(**kwargs)

    def to_internal_value(self, data):
        if getattr(data, "size", 0) > self.max_mb * 1024 * 1024:
            raise serializers.ValidationError(_("Each photo must be at most {mb} MB.").format(mb=self.max_mb))
        upload = super().to_internal_value(data)
        try:
            return clean_photo(upload)
        except ValueError:
            raise serializers.ValidationError(
                _("This file isn't a photo we can use. Try a JPG, PNG or WebP photo.")
            ) from None
