from io import BytesIO

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

pytestmark = pytest.mark.django_db

ME_URL = "/api/users/me/"


def _png_upload(name="avatar.png"):
    buf = BytesIO()
    Image.new("RGB", (10, 10), "purple").save(buf, format="PNG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/png")


def test_me_requires_auth(api_client):
    res = api_client.get(ME_URL)
    assert res.status_code == 401


def test_get_me(auth_client, user):
    res = auth_client.get(ME_URL)
    assert res.status_code == 200
    assert res.data["id"] == user.id
    assert res.data["username"] == "alice"
    assert res.data["email"] == "alice@example.com"
    assert res.data["display_name"] == "Alice"
    expected_keys = {
        "id",
        "username",
        "display_name",
        "avatar_url",
        "title",
        "status_text",
        "status_emoji",
        "timezone",
        "last_seen_at",
        "email",
    }
    assert expected_keys <= set(res.data.keys())


def test_patch_me_profile_fields(auth_client, user):
    res = auth_client.patch(
        ME_URL,
        {
            "display_name": "Alice N.",
            "title": "Engineer",
            "status_text": "Deep work",
            "status_emoji": "🎧",
            "timezone": "Europe/Berlin",
        },
        format="json",
    )
    assert res.status_code == 200
    assert res.data["display_name"] == "Alice N."
    assert res.data["title"] == "Engineer"
    assert res.data["status_text"] == "Deep work"
    assert res.data["status_emoji"] == "🎧"
    assert res.data["timezone"] == "Europe/Berlin"
    user.refresh_from_db()
    assert user.display_name == "Alice N."


def test_patch_me_ignores_readonly_fields(auth_client, user):
    res = auth_client.patch(
        ME_URL,
        {"username": "hacker", "email": "hacker@example.com"},
        format="json",
    )
    assert res.status_code == 200
    user.refresh_from_db()
    assert user.username == "alice"
    assert user.email == "alice@example.com"


def test_patch_me_avatar_multipart(auth_client, settings, tmp_path):
    settings.MEDIA_ROOT = str(tmp_path)
    res = auth_client.patch(ME_URL, {"avatar": _png_upload()}, format="multipart")
    assert res.status_code == 200
    assert res.data["avatar_url"] is not None
    assert res.data["avatar_url"].startswith("http://testserver/media/avatars/")


def test_user_detail_public_shape(auth_client, other_user):
    res = auth_client.get(f"/api/users/{other_user.id}/")
    assert res.status_code == 200
    assert res.data["id"] == other_user.id
    assert res.data["username"] == "bob"
    assert "email" not in res.data
    expected_keys = {
        "id",
        "username",
        "display_name",
        "avatar_url",
        "title",
        "status_text",
        "status_emoji",
        "timezone",
        "last_seen_at",
    }
    assert set(res.data.keys()) == expected_keys


def test_user_detail_404(auth_client):
    res = auth_client.get("/api/users/999999/")
    assert res.status_code == 404
