import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

User = get_user_model()

REGISTER = "/api/auth/register/"
LOGIN = "/api/auth/login/"
REFRESH = "/api/auth/refresh/"
ME = "/api/auth/me/"
PASSWORD = "Reading-is-fun-42"


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def user(db):
    return User.objects.create_user(email="dana@example.com", password=PASSWORD, display_name="Dana")


@pytest.mark.django_db
def test_register_creates_user_and_returns_tokens(client):
    res = client.post(
        REGISTER,
        {"email": "New@Example.com", "display_name": "Noa", "gender": "F", "password": PASSWORD, "accept_terms": True},
    )
    assert res.status_code == 201
    assert res.data["user"]["gender"] == "F"
    assert {"access", "refresh", "user"} <= res.data.keys()
    assert res.data["user"]["email"] == "new@example.com"  # stored lowercase
    user = User.objects.get(email="new@example.com")
    assert user.check_password(PASSWORD)
    assert user.password != PASSWORD  # hashed, never plain text


def test_register_rejects_duplicate_email(client, user):
    res = client.post(
        REGISTER,
        {"email": "DANA@example.com", "display_name": "X", "gender": "F", "password": PASSWORD, "accept_terms": True},
    )
    assert res.status_code == 400
    assert "email" in res.data


@pytest.mark.django_db
def test_register_rejects_weak_password(client):
    res = client.post(
        REGISTER,
        {"email": "a@example.com", "display_name": "A", "gender": "M", "password": "123", "accept_terms": True},
    )
    assert res.status_code == 400


def test_login_with_email_and_password(client, user):
    res = client.post(LOGIN, {"email": "Dana@Example.com", "password": PASSWORD})
    assert res.status_code == 200
    assert res.data["user"]["display_name"] == "Dana"
    assert "access" in res.data and "refresh" in res.data


def test_login_wrong_password(client, user):
    res = client.post(LOGIN, {"email": "dana@example.com", "password": "wrong-password"})
    assert res.status_code == 401


def test_me_requires_token(client, user):
    assert client.get(ME).status_code == 401


def test_me_with_token_and_refresh(client, user):
    tokens = client.post(LOGIN, {"email": "dana@example.com", "password": PASSWORD}).data
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    res = client.get(ME)
    assert res.status_code == 200
    assert res.data["email"] == "dana@example.com"

    res = client.post(REFRESH, {"refresh": tokens["refresh"]})
    assert res.status_code == 200
    assert "access" in res.data


def test_me_update_display_name(client, user):
    client.force_authenticate(user)
    res = client.patch(ME, {"display_name": "Dana K", "email": "hacker@example.com"})
    assert res.status_code == 200
    user.refresh_from_db()
    assert user.display_name == "Dana K"
    assert user.email == "dana@example.com"  # email is read-only


@pytest.mark.django_db
def test_register_requires_gender(client):
    """Gender is asked at sign up, only so Hebrew can address the user correctly (אתה / את)."""
    base = {"email": "g@example.com", "display_name": "G", "password": PASSWORD, "accept_terms": True}
    assert client.post(REGISTER, base).data["gender"] == ["This field is required."]
    assert "gender" in client.post(REGISTER, {**base, "gender": "X"}).data
    assert "gender" in client.post(REGISTER, {**base, "gender": ""}).data
    assert client.post(REGISTER, {**base, "gender": "M"}).status_code == 201


def test_user_can_set_and_change_gender_but_not_clear_it(client, user):
    """Accounts from before genders existed have none; the site asks once and saves it with PATCH /me/."""
    assert user.gender == ""
    client.force_authenticate(user)
    assert client.get(ME).data["gender"] == ""
    assert client.patch(ME, {"gender": "F"}, format="json").data["gender"] == "F"
    assert client.patch(ME, {"gender": "M"}, format="json").data["gender"] == "M"
    assert client.patch(ME, {"gender": ""}, format="json").status_code == 400
    assert client.patch(ME, {"display_name": "  "}, format="json").status_code == 400
    user.refresh_from_db()
    assert (user.gender, user.display_name) == ("M", "Dana")


def test_others_see_gender_but_not_email(client, user):
    other = User.objects.create_user(email="o@example.com", password=PASSWORD, display_name="Omer", gender="M")
    client.force_authenticate(user)
    data = client.get(f"/api/users/{other.id}/").data
    assert data["gender"] == "M" and "email" not in data


DEMO = "/api/auth/demo/"


@pytest.mark.django_db
def test_demo_login_logs_in_as_the_demo_account(client, settings):
    """'Try the demo' on the login page: no password in the website's code, just this endpoint."""
    settings.DEMO_MODE = True
    settings.DEMO_LOGIN_EMAIL = "noa@demo.bookbazz.app"
    assert client.get(DEMO).data == {"available": False}  # no demo data yet
    assert client.post(DEMO).status_code == 404
    User.objects.create_user(email="noa@demo.bookbazz.app", password="bookbazz-demo", display_name="Noa", gender="F")
    assert client.get(DEMO).data == {"available": True}
    res = client.post(DEMO)
    assert res.status_code == 200
    assert res.data["user"]["display_name"] == "Noa"
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {res.data['access']}")
    assert client.get(ME).data["email"] == "noa@demo.bookbazz.app"


@pytest.mark.django_db
def test_demo_login_can_be_turned_off(client, settings):
    User.objects.create_user(email="noa@demo.bookbazz.app", password="bookbazz-demo", display_name="Noa")
    settings.DEMO_LOGIN_EMAIL = ""
    assert client.get(DEMO).data == {"available": False}
    assert client.post(DEMO).status_code == 404


@pytest.mark.django_db
def test_only_demo_logins_are_rate_limited(client, settings):
    settings.DEMO_MODE = True
    settings.DEMO_LOGIN_EMAIL = "noa@demo.bookbazz.app"
    User.objects.create_user(email="noa@demo.bookbazz.app", password="bookbazz-demo", display_name="Noa")
    for _ in range(25):  # every visit to the login page asks
        assert client.get(DEMO).status_code == 200
    codes = [client.post(DEMO).status_code for _ in range(21)]
    assert codes[:20] == [200] * 20 and codes[20] == 429


@pytest.mark.django_db
def test_no_demo_login_on_the_real_site(client, settings):
    """DEMO_MODE off (the real site): no "Try the demo", even if an account has the demo address."""
    settings.DEMO_MODE = False
    settings.DEMO_LOGIN_EMAIL = "noa@demo.bookbazz.app"
    User.objects.create_user(email="noa@demo.bookbazz.app", password="bookbazz-demo", display_name="Noa")
    assert client.get(DEMO).data == {"available": False}
    assert client.post(DEMO).status_code == 404


@pytest.mark.django_db
@pytest.mark.parametrize("email", ["noa@demo.bookbazz.app", "Someone@DEMO.bookbazz.app"])
def test_nobody_can_sign_up_with_the_demo_address(client, email):
    """Otherwise a stranger could own the demo account that "Try the demo" logs visitors into."""
    res = client.post(
        REGISTER, {"email": email, "display_name": "X", "gender": "F", "password": PASSWORD, "accept_terms": True}
    )
    assert res.status_code == 400 and "email" in res.data
    assert not User.objects.filter(email__iexact=email).exists()
