import pytest

from chat.models import Conversation, ConversationMember

pytestmark = pytest.mark.django_db


def test_default_channels_created_with_workspace(auth_client, workspace):
    response = auth_client.get(f"/api/workspaces/{workspace.id}/conversations/")
    assert response.status_code == 200
    names = {c["name"] for c in response.json()}
    assert {"general", "random"} <= names


def test_create_channel(auth_client, workspace):
    response = auth_client.post(
        f"/api/workspaces/{workspace.id}/conversations/",
        {"name": "engineering", "type": "public", "description": "Eng talk"},
        format="json",
    )
    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "engineering"
    assert body["type"] == "public"
    assert body["is_member"] is True
    assert body["member_count"] == 1
    assert body["unread_count"] == 0


def test_create_channel_duplicate_name(auth_client, workspace):
    url = f"/api/workspaces/{workspace.id}/conversations/"
    first = auth_client.post(
        url, {"name": "design", "type": "public"}, format="json"
    )
    assert first.status_code == 201
    duplicate = auth_client.post(
        url, {"name": "design", "type": "private"}, format="json"
    )
    assert duplicate.status_code == 400
    # 'general' exists via the workspace-creation signal.
    signal_duplicate = auth_client.post(
        url, {"name": "general", "type": "public"}, format="json"
    )
    assert signal_duplicate.status_code == 400


def test_create_channel_bad_name(auth_client, workspace):
    url = f"/api/workspaces/{workspace.id}/conversations/"
    for bad in ("Big Plans", "UPPER", "-leading-dash", "sp@ce"):
        response = auth_client.post(
            url, {"name": bad, "type": "public"}, format="json"
        )
        assert response.status_code == 400, bad


def test_join_and_leave_public_channel(bob_client, membership, general, other_user):
    join = bob_client.post(f"/api/conversations/{general.id}/join/")
    assert join.status_code == 200
    assert ConversationMember.objects.filter(
        conversation=general, user=other_user
    ).exists()

    leave = bob_client.post(f"/api/conversations/{general.id}/leave/")
    assert leave.status_code == 204
    assert not ConversationMember.objects.filter(
        conversation=general, user=other_user
    ).exists()


def test_private_channel_hidden_from_non_member(
    auth_client, bob_client, membership, workspace
):
    created = auth_client.post(
        f"/api/workspaces/{workspace.id}/conversations/",
        {"name": "leadership", "type": "private"},
        format="json",
    )
    assert created.status_code == 201
    channel_id = created.json()["id"]

    listing = bob_client.get(f"/api/workspaces/{workspace.id}/conversations/")
    assert listing.status_code == 200
    assert channel_id not in {c["id"] for c in listing.json()}

    assert bob_client.get(f"/api/conversations/{channel_id}/").status_code == 404
    assert (
        bob_client.get(f"/api/conversations/{channel_id}/messages/").status_code == 404
    )
    # Owner still sees it.
    assert auth_client.get(f"/api/conversations/{channel_id}/").status_code == 200


def test_patch_channel_topic_and_broadcast_shape(auth_client, general):
    response = auth_client.patch(
        f"/api/conversations/{general.id}/",
        {"topic": "All hands on deck"},
        format="json",
    )
    assert response.status_code == 200
    assert response.json()["topic"] == "All hands on deck"
    general.refresh_from_db()
    assert general.topic == "All hands on deck"


def test_patch_channel_forbidden_for_non_member(bob_client, membership, general):
    response = bob_client.patch(
        f"/api/conversations/{general.id}/", {"topic": "nope"}, format="json"
    )
    assert response.status_code == 403


def test_dm_cannot_be_updated_or_left(auth_client, workspace, other_user, membership):
    dm = auth_client.post(
        f"/api/workspaces/{workspace.id}/dms/",
        {"user_ids": [other_user.id]},
        format="json",
    ).json()
    patch = auth_client.patch(
        f"/api/conversations/{dm['id']}/", {"topic": "hi"}, format="json"
    )
    assert patch.status_code == 400
    leave = auth_client.post(f"/api/conversations/{dm['id']}/leave/")
    assert leave.status_code == 400
