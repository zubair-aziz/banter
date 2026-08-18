import pytest

pytestmark = pytest.mark.django_db

REGISTER_URL = "/api/auth/register/"
TOKEN_URL = "/api/auth/token/"
REFRESH_URL = "/api/auth/token/refresh/"


def test_register_ok(api_client):
    res = api_client.post(
        REGISTER_URL,
        {
            "username": "carol",
            "email": "carol@example.com",
            "password": "s3cure-pass-99",
            "display_name": "Carol Osei",
        },
        format="json",
    )
    assert res.status_code == 201
    assert set(res.data.keys()) == {"user", "access", "refresh"}
    user = res.data["user"]
    assert user["username"] == "carol"
    assert user["email"] == "carol@example.com"
    assert user["display_name"] == "Carol Osei"
    assert user["avatar_url"] is None
    assert user["timezone"] == "UTC"
    assert res.data["access"] and res.data["refresh"]


def test_register_duplicate_email(api_client, user):
    res = api_client.post(
        REGISTER_URL,
        {
            "username": "alice2",
            "email": "alice@example.com",
            "password": "s3cure-pass-99",
        },
        format="json",
    )
    assert res.status_code == 400
    assert "email" in res.data


def test_register_missing_fields(api_client):
    res = api_client.post(REGISTER_URL, {"username": "nopass"}, format="json")
    assert res.status_code == 400
    assert "email" in res.data
    assert "password" in res.data


def test_token_via_username(api_client, user):
    res = api_client.post(
        TOKEN_URL, {"username": "alice", "password": "pass12345"}, format="json"
    )
    assert res.status_code == 200
    assert "access" in res.data
    assert "refresh" in res.data


def test_token_via_email(api_client, user):
    res = api_client.post(
        TOKEN_URL,
        {"username": "alice@example.com", "password": "pass12345"},
        format="json",
    )
    assert res.status_code == 200
    assert "access" in res.data
    assert "refresh" in res.data


def test_token_wrong_password(api_client, user):
    res = api_client.post(
        TOKEN_URL, {"username": "alice", "password": "wrong-pass"}, format="json"
    )
    assert res.status_code == 401


def test_token_refresh(api_client, user):
    tokens = api_client.post(
        TOKEN_URL, {"username": "alice", "password": "pass12345"}, format="json"
    ).data
    res = api_client.post(REFRESH_URL, {"refresh": tokens["refresh"]}, format="json")
    assert res.status_code == 200
    assert "access" in res.data
