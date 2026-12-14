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
    res = client.post(REGISTER, {"email": "New@Example.com", "display_name": "Noa", "password": PASSWORD})
    assert res.status_code == 201
    assert {"access", "refresh", "user"} <= res.data.keys()
    assert res.data["user"]["email"] == "new@example.com"  # stored lowercase
    user = User.objects.get(email="new@example.com")
    assert user.check_password(PASSWORD)
    assert user.password != PASSWORD  # hashed, never plain text


def test_register_rejects_duplicate_email(client, user):
    res = client.post(REGISTER, {"email": "DANA@example.com", "display_name": "X", "password": PASSWORD})
    assert res.status_code == 400
    assert "email" in res.data


@pytest.mark.django_db
def test_register_rejects_weak_password(client):
    res = client.post(REGISTER, {"email": "a@example.com", "display_name": "A", "password": "123"})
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
