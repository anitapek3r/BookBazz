"""
Uploaded photos. A photo is never stored as it came: it is decoded, made a sensible size and written again as a new JPEG.
That proves it really is a photo, and leaves behind everything else in the file, above all where a phone took it.
"""

import io
import uuid

from django.core.files.base import ContentFile
from django.utils.translation import gettext as _
from PIL import Image, ImageOps
from rest_framework import serializers

MAX_MB = 5
MAX_SIDE = 2400  # big enough for every screen
FORMATS = {"JPEG", "MPO", "PNG", "WEBP", "GIF", "BMP", "TIFF"}
MAX_PIXELS = 50_000_000  # a small file can unpack into an enormous picture and fill the server's memory


def open_photo(upload, max_side=MAX_SIDE, formats=FORMATS) -> Image.Image:
    """The photo the right way up, at most max_side px, on white where it was see-through. ValueError if unusable."""
    try:
        upload.seek(0)
        with Image.open(upload) as original:
            if original.format not in formats or original.width * original.height > MAX_PIXELS:
                raise ValueError("unsupported image")
            colours = original.info.get("icc_profile") if original.mode in ("RGB", "RGBA", "P") else None
            original.draft("RGB", (max_side, max_side))  # a big JPEG is unpacked smaller: quicker, less memory
            see_through = original.mode in ("RGBA", "LA", "PA") or "transparency" in original.info
            image = original.convert("RGBA" if see_through else "RGB")
            image.thumbnail((max_side, max_side))
            image.info = {}
            # phones write "this side up" next to the photo
            turn = original.getexif().get(0x0112)
            if turn:
                image.getexif()[0x0112] = turn
                image = ImageOps.exif_transpose(image)
    except ValueError:
        raise
    except Exception as e:  # Pillow raises many kinds of errors for broken files
        raise ValueError("broken image") from e
    flat = Image.new("RGB", image.size, "white")  # JPEG has no transparency
    flat.paste(image, mask=image.getchannel("A") if image.mode == "RGBA" else None)
    if colours:
        flat.info["icc_profile"] = colours  # without it, photos from newer phones look pale
    return flat


def as_jpeg(image: Image.Image, quality=88) -> ContentFile:
    out = io.BytesIO()
    image.save(out, "JPEG", quality=quality, optimize=True, icc_profile=image.info.get("icc_profile"))
    return ContentFile(out.getvalue(), name=f"{uuid.uuid4().hex}.jpg")  # the file's own name may say something too


class PhotoField(serializers.ImageField):
    """An uploaded photo, already cleaned: ready to be stored."""

    def to_internal_value(self, data):
        if getattr(data, "size", 0) > MAX_MB * 1024 * 1024:
            raise serializers.ValidationError(_("Photos must be at most {mb} MB.").format(mb=MAX_MB))
        photo = super().to_internal_value(data)
        try:
            return as_jpeg(open_photo(photo))
        except ValueError:
            raise serializers.ValidationError(
                _("This file isn't a photo we can use. Try a JPG, PNG or WebP photo.")
            ) from None
