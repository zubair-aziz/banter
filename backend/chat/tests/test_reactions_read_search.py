import pytest

from notifications.models import Notification

pytestmark = pytest.mark.django_db


def _post_message(client, conversation_id, content, **extra):
    payload = {"content": content, **extra}
    return client.post(
        f"/api/conversations/{conversation_id}/messages/", payload, format="json"
    )


def test_reaction_toggle_on_off(auth_client, general, user):
    message_id = _post_message(auth_client, general.id, "React to me").json()["id"]
    url = f"/api/messages/{message_id}/reactions/"

    added = auth_client.post(url, {"emoji": "👍"}, format="json")
    assert added.status_code == 200
    body = added.json()
    assert body["message_id"] == message_id
    assert body["conversation_id"] == general.id
    assert body["reactions"] == [
        {
            "emoji": "👍",
            "count": 1,
            "users": [
                {
                    "id": user.id,
                    "username": "alice",
                    "display_name": "Alice",
                    "avatar_url": None,
                }
            ],
        }
    ]

    removed = auth_client.post(url, {"emoji": "👍"}, format="json")
    assert removed.status_code == 200
    assert removed.json()["reactions"] == []


def test_unread_count_then_read_resets(
    auth_client, bob_client, membership, workspace, general
):
    _post_message(bob_client, general.id, "Bob says hi")

    listing = auth_client.get(
        f"/api/workspaces/{workspace.id}/conversations/"
    ).json()
    row = next(c for c in listing if c["id"] == general.id)
    assert row["unread_count"] == 1

    read = auth_client.post(f"/api/conversations/{general.id}/read/")
    assert read.status_code == 200
    body = read.json()
    assert body["conversation_id"] == general.id
    assert body["last_read_at"]

    listing = auth_client.get(
        f"/api/workspaces/{workspace.id}/conversations/"
    ).json()
    row = next(c for c in listing if c["id"] == general.id)
    assert row["unread_count"] == 0


def test_own_messages_do_not_count_as_unread(auth_client, workspace, general):
    _post_message(auth_client, general.id, "My own message")
    listing = auth_client.get(
        f"/api/workspaces/{workspace.id}/conversations/"
    ).json()
    row = next(c for c in listing if c["id"] == general.id)
    assert row["unread_count"] == 0


def test_search_finds_by_content_respecting_visibility(
    auth_client, bob_client, membership, workspace, general
):
    _post_message(auth_client, general.id, "The quarterly deployment checklist")
    private = auth_client.post(
        f"/api/workspaces/{workspace.id}/conversations/",
        {"name": "secret-plans", "type": "private"},
        format="json",
    ).json()
    _post_message(auth_client, private["id"], "Confidential roadmap details")

    url = f"/api/workspaces/{workspace.id}/search/"
    found = bob_client.get(url, {"q": "deployment"}).json()
    assert len(found["messages"]) == 1
    assert found["messages"][0]["conversation"]["id"] == general.id
    assert "deployment" in found["messages"][0]["content"]

    hidden = bob_client.get(url, {"q": "roadmap"}).json()
    assert hidden["messages"] == []

    # The owner can find their private message.
    visible = auth_client.get(url, {"q": "roadmap"}).json()
    assert len(visible["messages"]) == 1

    # Channels and users sections.
    channels = bob_client.get(url, {"q": "gener"}).json()["channels"]
    assert general.id in {c["id"] for c in channels}
    assert "secret-plans" not in {c["name"] for c in channels}
    users = bob_client.get(url, {"q": "ali"}).json()["users"]
    assert "alice" in {u["username"] for u in users}


def test_deleted_messages_excluded_from_search(auth_client, workspace, general):
    message_id = _post_message(
        auth_client, general.id, "ephemeral announcement"
    ).json()["id"]
    auth_client.delete(f"/api/messages/{message_id}/")
    found = auth_client.get(
        f"/api/workspaces/{workspace.id}/search/", {"q": "ephemeral"}
    ).json()
    assert found["messages"] == []


def test_mention_creates_notification(
    auth_client, bob_client, membership, general, user, other_user
):
    response = _post_message(bob_client, general.id, "ping @alice about the release")
    assert response.status_code == 201
    message_id = response.json()["id"]
    assert response.json()["mentioned_user_ids"] == [user.id]

    notification = Notification.objects.get(user=user, type="mention")
    assert notification.actor_id == other_user.id
    assert notification.conversation_id == general.id
    assert notification.message_id == message_id
    assert notification.is_read is False

    # No self-notification for the sender.
    assert not Notification.objects.filter(user=other_user).exists()


def test_thread_reply_creates_notification(
    auth_client, bob_client, membership, general, user
):
    parent_id = _post_message(auth_client, general.id, "Thread root").json()["id"]
    _post_message(bob_client, general.id, "A reply", parent_id=parent_id)
    assert Notification.objects.filter(
        user=user, type="thread_reply", message__parent_id=parent_id
    ).exists()
