"""Profile pictures (users/pictures.py): what is stored, who sees it, and what is refused."""

import io

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.db.models.fields.files import FieldFile
from PIL import Image
from rest_framework.test import APIClient

from config import photos
from safety.models import Report
from users import pictures

User = get_user_model()
ME = "/api/auth/me/"
PICTURE = "/api/auth/me/picture/"

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


@pytest.fixture
def dana():
    return User.objects.create_user(email="dana@example.com", password="x-Strong-pass-1", display_name="Dana")


def api(user=None):
    client = APIClient()
    if user:
        client.force_authenticate(user)
    return client


def photo(size=(90, 30), image_format="JPEG", mode="RGB", **save):
    """Three equal parts from left to right: red, green, blue."""
    image = Image.new(mode, size, "red")
    third = size[0] // 3
    image.paste("lime", (third, 0, 2 * third, size[1]))
    image.paste("blue", (2 * third, 0, size[0], size[1]))
    out = io.BytesIO()
    image.save(out, image_format, **save)
    return SimpleUploadedFile("me.jpg", out.getvalue(), content_type="image/jpeg")


@pytest.fixture
def put(django_capture_on_commit_callbacks):
    def send(user, upload):
        with django_capture_on_commit_callbacks(execute=True):
            return api(user).put(PICTURE, {"image": upload}, format="multipart")

    return send


def files(media):
    return [path for path in media.rglob("*") if path.is_file()]


def near(color, expected):
    return all(abs(a - b) < 40 for a, b in zip(color, expected, strict=True))


def test_the_middle_of_the_photo_is_kept_as_a_small_square(put, dana, media):
    assert api(dana).get(ME).data["picture"] is None
    res = put(dana, photo())
    assert res.status_code == 200 and res.data["picture"].startswith("/media/profiles/")
    assert api(dana).get(ME).data["picture"] == res.data["picture"]
    [file] = files(media)
    with Image.open(file) as saved:
        assert (saved.format, saved.size) == ("JPEG", (512, 512))
        assert all(near(saved.getpixel((x, 256)), (0, 255, 0)) for x in (20, 256, 490))


def test_where_and_how_it_was_taken_is_not_kept(put, dana, media):
    exif = Image.Exif()
    exif[0x0112] = 6  # "turn me a quarter to the right"
    exif[0x010F] = "A phone"
    exif.get_ifd(0x8825)[1] = "N"  # GPS
    assert put(dana, photo((30, 90), exif=exif)).status_code == 200
    [file] = files(media)
    assert b"A phone" not in file.read_bytes()
    with Image.open(file) as saved:
        assert not saved.getexif()
        # turned, so the colours now go from top to bottom
        assert near(saved.getpixel((256, 60)), (255, 0, 0)) and near(saved.getpixel((256, 450)), (0, 0, 255))


def test_a_see_through_png_gets_a_white_background(put, dana, media):
    out = io.BytesIO()
    Image.new("RGBA", (40, 40), (0, 0, 0, 0)).save(out, "PNG")
    assert put(dana, SimpleUploadedFile("me.png", out.getvalue())).status_code == 200
    with Image.open(files(media)[0]) as saved:
        assert near(saved.getpixel((5, 5)), (255, 255, 255))


def test_changing_and_removing_delete_the_old_file(put, dana, media, django_capture_on_commit_callbacks):
    first = put(dana, photo()).data["picture"]
    second = put(dana, photo()).data["picture"]
    assert first != second and len(files(media)) == 1
    with django_capture_on_commit_callbacks(execute=True):
        res = api(dana).delete(PICTURE)
    assert res.status_code == 200 and res.data["picture"] is None and files(media) == []
    assert api(dana).delete(PICTURE).status_code == 200  # nothing to remove is fine too


@pytest.mark.parametrize(
    "content", [b"", b"not a photo", b"<svg xmlns='http://www.w3.org/2000/svg'/>", b"\xff\xd8\xff\xe0broken"]
)
def test_other_files_are_refused_and_the_old_picture_stays(put, dana, media, content):
    before = put(dana, photo()).data["picture"]
    res = put(dana, SimpleUploadedFile("me.jpg", content, content_type="image/jpeg"))
    assert res.status_code == 400
    assert api(dana).get(ME).data["picture"] == before and len(files(media)) == 1


def test_a_cut_off_photo_and_an_unusual_format_are_refused(put, dana):
    whole = photo((300, 300)).read()
    assert put(dana, SimpleUploadedFile("me.jpg", whole[: len(whole) // 2])).status_code == 400
    assert put(dana, photo(image_format="TIFF")).status_code == 400


def test_too_big_photos_are_refused(put, dana, monkeypatch):
    monkeypatch.setattr(photos, "MAX_PIXELS", 90 * 30 - 1)
    assert put(dana, photo()).status_code == 400
    monkeypatch.setattr(pictures, "MAX_PICTURE_MB", 0)
    res = put(dana, photo((3, 3)))
    assert res.status_code == 400 and "at most" in str(res.data)


def test_only_with_a_login_and_only_my_own(put, dana):
    assert api().put(PICTURE, {"image": photo()}, format="multipart").status_code == 401
    assert api().delete(PICTURE).status_code == 401
    ben = User.objects.create_user(email="ben@example.com", password="x-Strong-pass-1", display_name="Ben")
    put(ben, photo())
    assert api(dana).get(ME).data["picture"] is None
    # not through the normal account form either
    api(dana).patch(ME, {"picture": "listings/someone.jpg"}, format="json")
    assert api(dana).get(ME).data["picture"] is None


def test_other_readers_see_it_on_the_profile_and_in_the_chat(put, dana):
    from books.models import Listing
    from chat.services import start_conversation

    ben = User.objects.create_user(email="ben@example.com", password="x-Strong-pass-1", display_name="Ben")
    book = Listing.objects.create(owner=dana, library="SELL", title="Dune", author="F", language="EN", price=30)
    conversation, _created = start_conversation(ben, book)
    picture = put(dana, photo()).data["picture"]
    assert api(ben).get(f"/api/users/{dana.id}/").data["picture"] == picture
    assert api(ben).get(f"/api/conversations/{conversation.id}/").data["other_user"]["picture"] == picture


def test_a_storage_that_cannot_delete_does_not_break_saving(put, dana, monkeypatch, caplog):
    put(dana, photo())

    def fail(self, name):
        raise OSError("no connection")

    monkeypatch.setattr(FieldFile(dana, dana._meta.get_field("picture"), "x").storage.__class__, "delete", fail)
    assert put(dana, photo()).status_code == 200
    assert "could not be deleted" in caplog.text


def test_moderators_can_see_and_remove_it(put, dana, client):
    picture = put(dana, photo()).data["picture"]
    ben = User.objects.create_user(email="ben@example.com", password="x-Strong-pass-1", display_name="Ben")
    api(ben).post("/api/reports/", {"kind": "USER", "id": dana.id, "reason": "OFFENSIVE"}, format="json")
    report = Report.objects.get()
    assert report.snapshot["photo"] == picture

    client.force_login(User.objects.create_superuser(email="boss@example.com", password="x", display_name="Boss"))
    assert picture.encode() in client.get(f"/admin/users/user/{dana.id}/change/").content
    client.post("/admin/safety/report/", {"action": "remove_pictures", "_selected_action": [report.pk]})
    dana.refresh_from_db()
    report.refresh_from_db()
    assert not dana.picture and report.status == "ACTED"

    put(dana, photo())
    client.post("/admin/users/user/", {"action": "remove_pictures", "_selected_action": [dana.pk]})
    dana.refresh_from_db()
    assert not dana.picture


def test_a_visitors_picture_on_a_demo_reader_goes_away_at_the_next_start(put, dana):
    noa = User.objects.create_user(email="noa@demo.bookbazz.app", password="x", display_name="Noa", gender="F")
    put(noa, photo())
    mine = put(dana, photo()).data["picture"]
    call_command("seed_demo")
    noa.refresh_from_db()
    assert not noa.picture
    assert api(dana).get(ME).data["picture"] == mine
