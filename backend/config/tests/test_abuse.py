"""What a visitor with bad intentions tries: guessing passwords, faking an address, huge files, spam, odd requests."""

import io
import json

import pytest
from django.conf import settings as conf
from django.contrib.auth import authenticate, get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from PIL import Image
from rest_framework.test import APIClient

from ai import gemini, openrouter
from books.models import MAX_BUNDLE_BOOKS, MAX_DETAILS, Genre, Listing, ListingPhoto
from chat.models import Message
from config import photos
from config.visitors import client_ip
from safety.models import Report
from users.pictures import remove_picture, set_picture

User = get_user_model()
PASSWORD = "Reading-is-fun-42"
LOGIN = "/api/auth/login/"
TOO_BIG = 2**70  # doesn't fit in a database's integers

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def make(name):
    return User.objects.create_user(
        email=f"{name.lower()}@example.com", password=PASSWORD, display_name=name, gender="F"
    )


@pytest.fixture
def dana():
    return make("Dana")


@pytest.fixture
def ben():
    return make("Ben")


def client(user=None):
    api = APIClient()
    if user:
        api.force_authenticate(user)
    return api


def picture(size=(60, 30), image_format="JPEG", mode="RGB", colour="red", **save):
    out = io.BytesIO()
    Image.new(mode, size, colour).save(out, image_format, **save)
    return SimpleUploadedFile("at-home.jpg", out.getvalue(), content_type="image/jpeg")


def phone_photo():
    exif = Image.Exif()
    exif[0x0110] = "PhoneX"
    exif[0x0112] = 6  # "turn me to the right"
    exif.get_ifd(0x8825).update({1: "N", 2: (32.0, 5.0, 7.0), 3: "E", 4: (34.0, 46.0, 9.0)})  # where it was taken
    return picture(exif=exif, comment=b"my street")


def book(owner, **more):
    values = {"title": "Dune", "author": "Frank Herbert", "language": "EN", "condition": "GOOD", "price": 10} | more
    listing = Listing.objects.create(owner=owner, library="SELL", **values)
    listing.genres.add(Genre.objects.first())
    return listing


def form(**more):
    values = {"library": "SELL", "title": "Dune", "author": "Frank Herbert", "condition": "GOOD", "language": "EN"}
    return values | {"price": "5", "genres": [Genre.objects.first().pk], "uploaded_photos": [picture()]} | more


def chat(buyer, seller):
    api = client(buyer)
    return api, api.post("/api/conversations/", {"listing_id": book(seller).pk}).data["id"]


# --------------------------------------------------------------------------- photos


def assert_clean(field):
    raw = field.open().read()
    assert b"PhoneX" not in raw and b"my street" not in raw and "at-home" not in field.name
    with Image.open(io.BytesIO(raw)) as saved:
        assert saved.size == (30, 60)  # turned the right way up
        assert not saved.getexif() and not saved.getexif().get_ifd(0x8825)


def test_the_place_a_photo_was_taken_is_never_stored(dana, ben):
    api = client(dana)
    created = api.post("/api/listings/", form(uploaded_photos=[phone_photo()]), format="multipart")
    assert created.status_code == 201
    address = f"/api/listings/{created.data['id']}/photos/"
    added = api.post(address, {"image": phone_photo()}, format="multipart")
    assert added.status_code == 201
    assert api.patch(f"{address}{added.data['id']}/", {"image": phone_photo()}, format="multipart").status_code == 200
    saved = ListingPhoto.objects.all()
    assert len(saved) == 2
    for photo in saved:
        assert_clean(photo.image)

    api, chat_id = chat(ben, dana)
    assert api.post(f"/api/conversations/{chat_id}/messages/", {"image": phone_photo()}).status_code == 201
    assert_clean(Message.objects.get(kind="IMAGE").image)


def test_see_through_parts_become_white_and_colours_are_kept():
    clear = photos.open_photo(picture(image_format="PNG", mode="RGBA", colour=(0, 0, 0, 0)))
    assert clear.mode == "RGB" and clear.getpixel((5, 5)) == (255, 255, 255)
    jpeg = photos.as_jpeg(photos.open_photo(picture(icc_profile=b"colours of this phone")))
    assert Image.open(jpeg).info["icc_profile"] == b"colours of this phone"


def test_big_photos_are_made_smaller():
    assert photos.open_photo(picture((5000, 2500))).size == (2400, 1200)


def test_a_small_file_with_an_enormous_picture_is_refused(dana, monkeypatch):
    monkeypatch.setattr(photos, "MAX_PIXELS", 100 * 100 - 1)
    huge = {"image": picture((100, 100), "PNG")}
    listing = book(dana)
    res = client(dana).post(f"/api/listings/{listing.pk}/photos/", huge, format="multipart")
    assert res.status_code == 400 and not listing.photos.exists()


@pytest.mark.parametrize(("address", "status"), [("/api/ai/read-cover/", 422), ("/api/ai/read-shelf/", 422)])
def test_the_ai_never_unpacks_an_enormous_picture(dana, address, status, settings):
    settings.OPENROUTER_API_KEY = "test"
    pixels = picture((9000, 6000), "PNG", mode="1", colour=0)  # 54 million, in a few KB
    assert pixels.size < 50_000
    assert client(dana).post(address, {"image": pixels}, format="multipart").status_code == status


def test_deleting_a_book_deletes_its_photos(dana, django_capture_on_commit_callbacks):
    listing = book(dana)
    photo = ListingPhoto.objects.create(listing=listing, image=picture())
    with django_capture_on_commit_callbacks(execute=True):
        assert client(dana).delete(f"/api/listings/{listing.pk}/").status_code == 204
    assert not photo.image.storage.exists(photo.image.name)


def test_photos_of_a_reported_book_stay_for_the_moderator(dana, ben, django_capture_on_commit_callbacks):
    listing = book(dana)
    photo = ListingPhoto.objects.create(listing=listing, image=picture())
    client(ben).post("/api/reports/", {"kind": "LISTING", "id": listing.pk, "reason": "SCAM"})
    assert Report.objects.count() == 1
    with django_capture_on_commit_callbacks(execute=True):
        client(dana).delete(f"/api/listings/{listing.pk}/")
    assert photo.image.storage.exists(photo.image.name)


def test_the_owner_cant_swap_the_photos_of_a_reported_book(dana, ben):
    listing = book(dana)
    first, second = (ListingPhoto.objects.create(listing=listing, image=picture(), position=i) for i in range(2))
    names = [first.image.name, second.image.name]
    client(ben).post("/api/reports/", {"kind": "LISTING", "id": listing.pk, "reason": "SCAM"})
    address = f"/api/listings/{listing.pk}/photos"
    assert client(dana).patch(f"{address}/{first.pk}/", {"image": picture()}).status_code == 200
    assert client(dana).delete(f"{address}/{second.pk}/").status_code == 204
    assert all(first.image.storage.exists(name) for name in names)  # the moderator still sees what was reported


def test_photos_of_a_removed_book_cant_be_changed(dana):
    listing = book(dana)
    photo = ListingPhoto.objects.create(listing=listing, image=picture())
    Listing.objects.filter(pk=listing.pk).update(status="HIDDEN")
    address = f"/api/listings/{listing.pk}/photos/"
    api = client(dana)
    answers = [
        api.post(address, {"image": picture()}),
        api.patch(f"{address}{photo.pk}/", {"image": picture()}),
        api.delete(f"{address}{photo.pk}/"),
        api.post(f"{address}{photo.pk}/rotate/"),
        api.post(f"{address}{photo.pk}/cover/"),
    ]
    assert [answer.status_code for answer in answers] == [400] * 5
    assert ListingPhoto.objects.get(listing=listing).image.name == photo.image.name


def test_a_reported_profile_picture_stays_until_the_moderator_removes_it(dana, ben, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        set_picture(dana, picture())
    storage, name = dana.picture.storage, dana.picture.name
    client(ben).post("/api/reports/", {"kind": "USER", "id": dana.pk, "reason": "OFFENSIVE"})
    with django_capture_on_commit_callbacks(execute=True):
        client(dana).delete("/api/auth/me/picture/")
    assert storage.exists(name)
    with django_capture_on_commit_callbacks(execute=True):
        set_picture(dana, picture())
        second = dana.picture.name
        remove_picture(dana, by_moderator=True)
    assert not storage.exists(second)


# --------------------------------------------------------------------------- logging in


def log_in(email, password, address="1.1.1.1"):
    return client().post(LOGIN, {"email": email, "password": password}, REMOTE_ADDR=address)


def test_guessing_a_password_has_to_wait(dana):
    for _ in range(10):
        assert log_in(dana.email, "wrong").status_code == 401
    blocked = log_in(dana.email.upper(), PASSWORD)  # even the right one, or guessing could go on
    assert blocked.status_code == 429 and "15 minutes" in blocked.data["detail"]
    assert log_in(dana.email, PASSWORD, address="2.2.2.2").status_code == 200  # the owner isn't locked out


def test_a_right_password_starts_the_count_again(dana):
    for _ in range(3):
        for _ in range(9):
            log_in(dana.email, "wrong")
        assert log_in(dana.email, PASSWORD).status_code == 200


def test_one_password_on_many_accounts_has_to_wait(dana):
    for n in range(50):
        assert log_in(f"reader{n}@example.com", "wrong").status_code == 401
    assert log_in(dana.email, PASSWORD).status_code == 429


def test_the_admin_login_is_limited_too(dana):
    User.objects.filter(pk=dana.pk).update(is_staff=True)
    page = Client()
    for _ in range(10):
        page.post("/admin/login/", {"username": dana.email, "password": "wrong"})
    assert page.post("/admin/login/", {"username": dana.email, "password": PASSWORD}).status_code == 200  # not in
    assert authenticate(username=dana.email, password=PASSWORD) == dana  # the account itself is fine


# --------------------------------------------------------------------------- limits


@pytest.mark.parametrize("behind_cloudflare", [True, False])
def test_a_made_up_address_doesnt_avoid_a_limit(settings, behind_cloudflare):
    settings.BEHIND_CLOUDFLARE = behind_cloudflare
    codes = []
    for n in range(21):
        fake = {"HTTP_X_FORWARDED_FOR": f"9.9.9.{n}, 5.5.5.5"}
        fake["HTTP_CF_CONNECTING_IP"] = "5.5.5.5" if behind_cloudflare else f"9.9.9.{n}"
        body = {"key": "1.x", "password": "q"}
        codes.append(client().post("/api/auth/password/reset/", body, **fake).status_code)
    assert codes[:20] == [400] * 20 and codes[20] == 429


def test_visitors_behind_cloudflare_are_counted_one_by_one(settings):
    settings.BEHIND_CLOUDFLARE = True
    for n in range(25):
        body = {"key": "1.x", "password": "q"}
        res = client().post("/api/auth/password/reset/", body, HTTP_CF_CONNECTING_IP=f"5.5.5.{n}")
        assert res.status_code == 400


def test_all_ipv6_addresses_of_one_home_are_one_visitor(rf):
    def visitor(address):
        return client_ip(rf.get("/", REMOTE_ADDR=address))

    assert visitor("2001:db8:1:2::5") == visitor("2001:db8:1:2:ffff::9") != visitor("2001:db8:1:3::5")


def test_new_accounts_are_limited():
    codes = [client().post("/api/auth/register/", {}).status_code for _ in range(21)]
    assert codes == [400] * 20 + [429]


def test_messages_are_limited(dana, ben):
    api, chat_id = chat(ben, dana)
    address = f"/api/conversations/{chat_id}/messages/"
    codes = [api.post(address, {"text": "hi"}).status_code for _ in range(61)]
    assert codes == [201] * 60 + [429]
    assert api.get(address).status_code == 200  # reading goes on


def test_new_books_photos_and_isbn_lookups_are_limited(dana):
    listing = book(dana)
    api = client(dana)

    def codes(method, address, times):
        return [method(address, {}).status_code for _ in range(times)]

    assert codes(api.post, "/api/listings/", 61) == [400] * 60 + [429]
    assert codes(api.post, f"/api/listings/{listing.pk}/photos/", 301) == [400] * 300 + [429]
    assert codes(api.get, "/api/isbn/123/", 31) == [400] * 30 + [429]
    assert api.get("/api/listings/").status_code == 200  # looking goes on
    assert api.patch(f"/api/listings/{listing.pk}/", {"title": "New"}).status_code == 200


def ask(user, address="1.1.1.1"):
    return client(user).post("/api/agent/ask/", {"question": "How?"}, format="json", REMOTE_ADDR=address).status_code


def test_bazz_has_a_limit_per_day(dana, ben, monkeypatch):
    from ai.views import AskThrottle

    monkeypatch.setattr(AskThrottle, "rate", "1000/min")
    assert [ask(dana) for _ in range(101)] == [503] * 100 + [429]  # 503: the tests have no AI
    assert ask(ben) == 503
    body = {"mode": "random", "language": "ANY"}
    assert client(dana).post("/api/agent/suggest/", body, format="json").status_code == 200  # needs no AI


def test_visitors_of_the_demo_account_dont_share_a_limit(dana, settings):
    settings.DEMO_LOGIN_EMAIL = dana.email
    assert [ask(dana) for _ in range(13)] == [503] * 12 + [429]
    assert ask(dana, address="2.2.2.2") == 503


def test_the_whole_site_has_a_limit_on_ai_requests(settings, monkeypatch):
    settings.OPENROUTER_API_KEY, settings.AI_REQUESTS_PER_DAY = "test", 7
    sent = []
    monkeypatch.setattr(openrouter, "generate", lambda *args, **kwargs: sent.append(1))
    gemini.generate([])
    gemini.generate([], openrouter_model="the shelf reader's")  # counts as 5
    gemini.generate([])
    with pytest.raises(gemini.AIUnavailable):
        gemini.generate([])
    assert len(sent) == 3


def test_a_bundle_and_the_details_cant_be_endless(dana):
    api = client(dana)

    def send(books, **more):
        items = json.dumps([{"title": f"Part {n}"} for n in range(books)])
        return api.post("/api/listings/", form(is_bundle=True, bundle_items=items, **more), format="multipart")

    assert send(MAX_BUNDLE_BOOKS).status_code == 201
    assert "bundle_items" in send(MAX_BUNDLE_BOOKS + 1).data
    assert "details" in send(2, details="x" * (MAX_DETAILS + 1)).data
    draft = book(dana, status="DRAFT")
    assert api.patch(f"/api/listings/{draft.pk}/", {"details": "x" * (MAX_DETAILS + 1)}).status_code == 400


# --------------------------------------------------------------------------- odd requests


def test_odd_requests_get_an_answer_instead_of_an_error(dana):
    api, draft = client(dana), book(dana, status="DRAFT")
    assert client().post("/api/auth/password/forgot/", [], format="json").status_code == 400
    assert api.post(f"/api/listings/{draft.pk}/publish/", [1], format="json").status_code == 400
    suggest = {"mode": "random", "language": "ANY", "exclude": [TOO_BIG]}
    assert api.post("/api/agent/suggest/", suggest, format="json").status_code == 400
    assert api.get(f"/api/market/?genre={TOO_BIG}").status_code == 400
    assert api.get(f"/api/market/?genre={Genre.objects.first().pk}").status_code == 200
    assert api.delete(f"/api/blocks/{TOO_BIG}/").status_code == 204


def test_no_other_website_can_show_ours_in_a_frame():
    text = (conf.BASE_DIR.parent / "render.yaml").read_text(encoding="utf-8")
    assert "name: X-Frame-Options\n        value: DENY" in text
