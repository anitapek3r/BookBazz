"""Phase 3: the refresh cookie, the admin's second step, error reports without personal data, backups."""

import json
import os
import subprocess
import sys
from io import StringIO

import pytest
from django.conf import settings as django_settings
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.test import Client
from django_otp.oath import totp
from django_otp.plugins.otp_static.models import StaticToken
from django_otp.plugins.otp_totp.models import TOTPDevice
from rest_framework.test import APIClient

from books.models import Genre, Listing
from users.models import PickupCity
from users.sessions import COOKIE

User = get_user_model()
PASSWORD = "Reading-is-fun-42"
SITE = {"HTTP_ORIGIN": "http://localhost:5173"}
EVIL = {"HTTP_ORIGIN": "https://evil.example"}

pytestmark = pytest.mark.django_db


@pytest.fixture
def user():
    return User.objects.create_user(email="dana@example.com", password=PASSWORD, display_name="Dana")


# --------------------------------------------------------------------------- refresh cookie


@pytest.fixture
def browser(settings, user):
    """A logged-in browser on the website, with the refresh token in its cookie."""
    settings.REFRESH_COOKIE = True
    client = APIClient()
    res = client.post("/api/auth/login/", {"email": user.email, "password": PASSWORD}, **SITE)
    assert res.status_code == 200
    client.login_answer = res
    return client


def test_the_page_never_sees_the_refresh_token(browser):
    res = browser.login_answer
    assert "refresh" not in res.data and res.data["refresh_cookie"] is True and res.data["access"]
    cookie = res.cookies[COOKIE]
    assert cookie["httponly"] and cookie["samesite"] == "Strict" and cookie["path"] == "/api/auth/"


def test_refreshing_with_the_cookie_replaces_it(browser):
    old = browser.cookies[COOKIE].value
    res = browser.post("/api/auth/refresh/", **SITE)
    assert res.status_code == 200 and "refresh" not in res.data
    assert browser.cookies[COOKIE].value != old
    browser.cookies[COOKIE] = old
    assert browser.post("/api/auth/refresh/", **SITE).status_code == 401  # each one works once


@pytest.mark.parametrize("origin", [EVIL, {}, {"HTTP_ORIGIN": "null"}])
def test_another_site_cannot_use_the_cookie(browser, origin):
    assert browser.post("/api/auth/refresh/", **origin).status_code == 403
    assert browser.post("/api/auth/logout/", **origin).status_code == 403
    assert browser.post("/api/auth/refresh/", **SITE).status_code == 200  # untouched


def test_another_site_cannot_plant_a_cookie(settings, user):
    settings.REFRESH_COOKIE = True
    res = APIClient().post("/api/auth/login/", {"email": user.email, "password": PASSWORD}, **EVIL)
    assert COOKIE not in res.cookies


def test_logout_ends_the_cookie_session(browser):
    old = browser.cookies[COOKIE].value
    res = browser.post("/api/auth/logout/", **SITE)
    assert res.status_code == 204 and res.cookies[COOKIE].value == ""
    browser.cookies[COOKIE] = old
    assert browser.post("/api/auth/refresh/", **SITE).status_code == 401


def test_no_cookie_and_no_token_is_refused(browser):
    browser.cookies.clear()
    assert browser.post("/api/auth/refresh/", **SITE).status_code in (400, 401)


def test_the_demo_keeps_the_token_in_the_answer(settings, user):
    settings.REFRESH_COOKIE = False
    res = APIClient().post("/api/auth/login/", {"email": user.email, "password": PASSWORD}, **SITE)
    assert res.data["refresh"] and COOKIE not in res.cookies


# --------------------------------------------------------------------------- admin

ADMIN = "/" + django_settings.ADMIN_URL


@pytest.fixture
def staff(settings):
    settings.ADMIN_2FA = True
    return User.objects.create_superuser(email="boss@example.com", password=PASSWORD, display_name="Boss")


def admin_login(code="", password=PASSWORD):
    client = Client()
    client.post(ADMIN + "login/", {"username": "boss@example.com", "password": password, "code": code})
    return client.get(ADMIN).status_code == 200


def app_code(user):
    return f"{totp(TOTPDevice.objects.get(user=user).bin_key):06d}"


def test_admin_needs_the_code_too(staff):
    assert not admin_login()  # no app set up: no way in
    call_command("admin_2fa", staff.email, stdout=StringIO())
    assert not admin_login()
    assert not admin_login("000000" if app_code(staff) != "000000" else "111111")


def test_admin_opens_with_password_and_code(staff):
    call_command("admin_2fa", staff.email, stdout=StringIO())
    code = app_code(staff)
    assert not admin_login(code, password="wrong")
    assert admin_login(code)
    assert not admin_login(code)  # seen over someone's shoulder: too late


def test_a_password_login_elsewhere_does_not_open_the_admin(staff):
    client = Client()
    client.force_login(staff)
    assert client.get(ADMIN).status_code == 302


def test_backup_codes_and_replacing_a_lost_phone(staff):
    call_command("admin_2fa", staff.email, stdout=StringIO())
    old = TOTPDevice.objects.get(user=staff).key
    backup = StaticToken.objects.filter(device__user=staff).first().token
    assert admin_login(backup) and not admin_login(backup)
    assert StaticToken.objects.filter(device__user=staff).count() == 9
    call_command("admin_2fa", staff.email, stdout=StringIO())
    assert TOTPDevice.objects.get(user=staff).key != old
    assert StaticToken.objects.filter(device__user=staff).count() == 10


def test_admin_2fa_is_for_staff_only(user):
    with pytest.raises(CommandError):
        call_command("admin_2fa", user.email, stdout=StringIO())


def test_admin_passwords_cannot_be_guessed(staff, settings):
    settings.ADMIN_2FA = False
    for _ in range(5):
        assert not admin_login(password="wrong")
    assert not admin_login()  # the right one, too late


# --------------------------------------------------------------------------- error reports


def test_error_reports_carry_no_personal_data():
    """A real report, made by Sentry's own code, of a request full of private things."""
    script = """
import django, json
from sentry_sdk.transport import Transport
class Keep(Transport):
    def capture_envelope(self, envelope):
        print("REPORT", json.dumps([item.payload.json for item in envelope.items], default=str))
from config import monitoring
monitoring.start("https://key@example.com/1", environment="test", transport=Keep)
django.setup()
from django.test import Client
from unittest import mock
def broken(*args, **kwargs):
    private = "secret-variable"
    raise RuntimeError("duplicate\\nDETAIL: Key (email)=(secret@example.com)")
with mock.patch("users.views.DemoLoginView.demo_user", broken):
    Client(raise_request_exception=False, headers={"Authorization": "Bearer secret-header"}).post(
        "/api/auth/demo/?token=secret-query", {"password": "secret-body"})
"""
    env = {**os.environ, "DJANGO_SETTINGS_MODULE": "config.settings", "ALLOWED_HOSTS": "testserver"}
    result = subprocess.run(
        [sys.executable, "-c", script], cwd=django_settings.BASE_DIR, env=env, capture_output=True, text=True
    )
    assert "REPORT" in result.stdout, result.stdout + result.stderr
    (report,) = [line for line in result.stdout.splitlines() if line.startswith("REPORT")]
    assert "RuntimeError" in report
    event = json.loads(report.removeprefix("REPORT "))[0]
    for exception in event["exception"]["values"]:  # the code lines around the error hold this test's own text
        for frame in exception["stacktrace"]["frames"]:
            for key in ("context_line", "pre_context", "post_context"):
                frame.pop(key, None)
    assert "secret" not in json.dumps(event)


# --------------------------------------------------------------------------- backups


@pytest.mark.django_db(transaction=True)  # real transactions, like when someone runs the command
def test_a_backup_can_be_restored(user, tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path / "media"
    PickupCity.objects.create(user=user, name="Haifa", full_name="Haifa, Israel", latitude=32.8, longitude=35)
    book = Listing.objects.create(
        owner=user, library="SELL", title="מומו", author="Michael Ende", condition="GOOD", language="HE", price=20
    )
    book.genres.add(Genre.objects.get_or_create(name="Fantasy")[0])
    genres = list(Genre.objects.order_by("pk").values_list("pk", "name"))
    call_command("backup_db", folder=str(tmp_path), stdout=StringIO())
    (file,) = tmp_path.glob("*.json.gz")

    with pytest.raises(CommandError):  # never over people's data
        call_command("restore_db", str(file), stdout=StringIO())

    User.objects.all().delete()
    call_command("restore_db", str(file), stdout=StringIO())
    again = User.objects.get(email="dana@example.com")
    assert again.check_password(PASSWORD) and again.pickup_cities.get().name == "Haifa"
    assert Listing.objects.get().title == "מומו" and Listing.objects.get().genres.count() == 1
    assert list(Genre.objects.order_by("pk").values_list("pk", "name")) == genres


# --------------------------------------------------------------------------- production settings


def test_production_settings_pass_djangos_security_check():
    """`check --deploy` with the settings of the real site; any warning fails."""
    env = {
        **os.environ,
        "DJANGO_SETTINGS_MODULE": "config.settings",
        "DEBUG": "False",
        "DEMO_MODE": "false",
        "SECRET_KEY": "k9$" + "aB3xZ7qLm2Wc8RtY5uPd" * 3,
        "ALLOWED_HOSTS": "api.example.com",
        "EMAIL_HOST": "smtp.example.com",
    }
    result = subprocess.run(
        [sys.executable, "manage.py", "check", "--deploy", "--fail-level", "WARNING"],
        cwd=django_settings.BASE_DIR,
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
