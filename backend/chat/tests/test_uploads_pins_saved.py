import io

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

pytestmark = pytest.mark.django_db


def _post_message(client, conversation_id, content, **extra):
    payload = {"content": content, **extra}
    return client.post(
        f"/api/conversations/{conversation_id}/messages/", payload, format="json"
    )


def _png_file(name="pic.png", size=(4, 3)):
    buffer = io.BytesIO()
    Image.new("RGB", size, color=(120, 40, 220)).save(buffer, format="PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


def test_upload_image_and_attach_to_message(auth_client, general):
    upload = auth_client.post(
        "/api/uploads/", {"file": _png_file()}, format="multipart"
    )
    assert upload.status_code == 201
    attachment = upload.json()
    assert attachment["image_width"] == 4
    assert attachment["image_height"] == 3
    assert attachment["content_type"] == "image/png"
    assert attachment["original_name"] == "pic.png"
    assert attachment["url"].startswith("http")

    posted = _post_message(
        auth_client, general.id, "Look at this", attachment_ids=[attachment["id"]]
    )
    assert posted.status_code == 201
    attached = posted.json()["attachments"]
    assert [a["id"] for a in attached] == [attachment["id"]]

    # An already-linked attachment cannot be attached again.
    reused = _post_message(
        auth_client, general.id, "Again", attachment_ids=[attachment["id"]]
    )
    assert reused.status_code == 400


def test_upload_non_image_has_no_dimensions(auth_client):
    upload = auth_client.post(
        "/api/uploads/",
        {
            "file": SimpleUploadedFile(
                "notes.txt", b"hello world", content_type="text/plain"
            )
        },
        format="multipart",
    )
    assert upload.status_code == 201
    body = upload.json()
    assert body["image_width"] is None
    assert body["image_height"] is None
    assert body["size"] == 11


def test_pins_add_list_remove(auth_client, general):
    message_id = _post_message(auth_client, general.id, "Pin me").json()["id"]
    pins_url = f"/api/conversations/{general.id}/pins/"

    created = auth_client.post(pins_url, {"message_id": message_id}, format="json")
    assert created.status_code == 201
    assert created.json()["message"]["id"] == message_id

    duplicate = auth_client.post(pins_url, {"message_id": message_id}, format="json")
    assert duplicate.status_code == 400

    listing = auth_client.get(pins_url)
    assert listing.status_code == 200
    body = listing.json()
    assert len(body) == 1
    assert body[0]["message"]["id"] == message_id
    assert body[0]["pinned_by"]["username"] == "alice"

    removed = auth_client.delete(f"{pins_url}{message_id}/")
    assert removed.status_code == 204
    assert auth_client.get(pins_url).json() == []


def test_save_toggle_and_saved_list(auth_client, workspace, general):
    message_id = _post_message(auth_client, general.id, "Keep this").json()["id"]
    save_url = f"/api/messages/{message_id}/save/"
    saved_url = f"/api/workspaces/{workspace.id}/saved/"

    saved = auth_client.post(save_url)
    assert saved.status_code == 200
    assert saved.json() == {"saved": True}

    listing = auth_client.get(saved_url)
    assert listing.status_code == 200
    body = listing.json()
    assert [m["id"] for m in body] == [message_id]
    assert body[0]["conversation"] == {
        "id": general.id,
        "name": "general",
        "type": "public",
    }

    unsaved = auth_client.post(save_url)
    assert unsaved.json() == {"saved": False}
    assert auth_client.get(saved_url).json() == []
