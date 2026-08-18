import pytest
from rest_framework.test import APIClient

from workspaces.models import Workspace, WorkspaceMembership


def client_for(a_user):
    """A fresh APIClient authenticated as ``a_user``.

    ``auth_client`` and ``api_client`` are the same underlying client (the
    conftest fixture authenticates and returns ``api_client``), so tests that
    need two identities must build a second client instead of
    re-authenticating the shared one.
    """
    client = APIClient()
    client.force_authenticate(user=a_user)
    return client

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def online_ids(monkeypatch):
    """Replace the realtime presence lookup with a controllable in-memory list."""
    ids = []
    monkeypatch.setattr(
        "realtime.presence.online_ids_sync", lambda workspace_id: list(ids)
    )
    return ids


def test_create_workspace_sets_owner_and_default_channels(auth_client, user):
    response = auth_client.post(
        "/api/workspaces/", {"name": "Test Space"}, format="json"
    )
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Test Space"
    assert data["slug"] == "test-space"
    assert data["owner_id"] == user.id
    assert data["my_role"] == "owner"
    assert data["member_count"] == 1

    membership = WorkspaceMembership.objects.get(workspace_id=data["id"], user=user)
    assert membership.role == "owner"

    from chat.models import Conversation

    names = set(
        Conversation.objects.filter(workspace_id=data["id"]).values_list(
            "name", flat=True
        )
    )
    assert {"general", "random"} <= names


def test_create_workspace_requires_name(auth_client):
    response = auth_client.post("/api/workspaces/", {}, format="json")
    assert response.status_code == 400
    assert "name" in response.json()


def test_slug_collision_gets_numeric_suffix(auth_client):
    first = auth_client.post("/api/workspaces/", {"name": "Acme Inc"}, format="json")
    second = auth_client.post("/api/workspaces/", {"name": "Acme Inc"}, format="json")
    assert first.json()["slug"] == "acme-inc"
    assert second.json()["slug"] == "acme-inc-2"


def test_list_workspaces_only_mine(auth_client, workspace, other_user):
    other_ws = Workspace.objects.create(name="Other Corp", owner=other_user)
    WorkspaceMembership.objects.create(
        workspace=other_ws, user=other_user, role="owner"
    )
    response = auth_client.get("/api/workspaces/")
    assert response.status_code == 200
    ids = [w["id"] for w in response.json()]
    assert ids == [workspace.id]


def test_detail_hidden_from_non_member(api_client, workspace, other_user):
    api_client.force_authenticate(user=other_user)
    response = api_client.get(f"/api/workspaces/{workspace.id}/")
    assert response.status_code == 404


def test_patch_workspace_requires_admin(
    auth_client, workspace, membership, other_user
):
    other_client = client_for(other_user)
    response = other_client.patch(
        f"/api/workspaces/{workspace.id}/", {"name": "Hacked"}, format="json"
    )
    assert response.status_code == 403

    response = auth_client.patch(
        f"/api/workspaces/{workspace.id}/", {"name": "Acme 2.0"}, format="json"
    )
    assert response.status_code == 200
    assert response.json()["name"] == "Acme 2.0"


def test_delete_workspace_owner_only(
    auth_client, workspace, membership, other_user
):
    membership.role = "admin"
    membership.save(update_fields=["role"])
    other_client = client_for(other_user)
    response = other_client.delete(f"/api/workspaces/{workspace.id}/")
    assert response.status_code == 403

    response = auth_client.delete(f"/api/workspaces/{workspace.id}/")
    assert response.status_code == 204
    assert not Workspace.objects.filter(pk=workspace.id).exists()


def test_members_list_with_presence(
    auth_client, workspace, membership, other_user, online_ids
):
    online_ids.append(other_user.id)
    response = auth_client.get(f"/api/workspaces/{workspace.id}/members/")
    assert response.status_code == 200
    members = {m["id"]: m for m in response.json()}
    assert set(members) == {workspace.owner_id, other_user.id}
    assert members[other_user.id]["role"] == "member"
    assert members[other_user.id]["is_online"] is True
    assert members[workspace.owner_id]["is_online"] is False
    assert members[other_user.id]["username"] == "bob"
    assert "joined_at" in members[other_user.id]


def test_members_list_requires_membership(api_client, workspace, django_user_model):
    outsider = django_user_model.objects.create_user(
        username="carol", email="carol@example.com", password="pass12345"
    )
    api_client.force_authenticate(user=outsider)
    response = api_client.get(f"/api/workspaces/{workspace.id}/members/")
    assert response.status_code == 403


def test_member_role_change_permission_matrix(
    auth_client, workspace, membership, other_user, user, django_user_model
):
    carol = django_user_model.objects.create_user(
        username="carol", email="carol@example.com", password="pass12345"
    )
    WorkspaceMembership.objects.create(workspace=workspace, user=carol, role="member")

    # A plain member cannot change roles.
    other_client = client_for(other_user)
    response = other_client.patch(
        f"/api/workspaces/{workspace.id}/members/{carol.id}/",
        {"role": "admin"},
        format="json",
    )
    assert response.status_code == 403

    # The owner can promote a member to admin.
    response = auth_client.patch(
        f"/api/workspaces/{workspace.id}/members/{other_user.id}/",
        {"role": "admin"},
        format="json",
    )
    assert response.status_code == 200
    assert response.json()["role"] == "admin"

    # An admin can change other members' roles.
    response = other_client.patch(
        f"/api/workspaces/{workspace.id}/members/{carol.id}/",
        {"role": "admin"},
        format="json",
    )
    assert response.status_code == 200
    assert response.json()["role"] == "admin"

    # Invalid role values are rejected.
    response = auth_client.patch(
        f"/api/workspaces/{workspace.id}/members/{carol.id}/",
        {"role": "owner"},
        format="json",
    )
    assert response.status_code == 400


def test_cannot_change_owner_role(
    api_client, workspace, membership, other_user, user
):
    membership.role = "admin"
    membership.save(update_fields=["role"])
    api_client.force_authenticate(user=other_user)
    response = api_client.patch(
        f"/api/workspaces/{workspace.id}/members/{user.id}/",
        {"role": "member"},
        format="json",
    )
    assert response.status_code == 400
    owner_membership = WorkspaceMembership.objects.get(workspace=workspace, user=user)
    assert owner_membership.role == "owner"


def test_remove_member_cleans_conversation_memberships(
    auth_client, workspace, membership, other_user
):
    from chat.models import Conversation, ConversationMember

    general = Conversation.objects.get(
        workspace=workspace, type="public", name="general"
    )
    ConversationMember.objects.get_or_create(conversation=general, user=other_user)

    response = auth_client.delete(
        f"/api/workspaces/{workspace.id}/members/{other_user.id}/"
    )
    assert response.status_code == 204
    assert not WorkspaceMembership.objects.filter(
        workspace=workspace, user=other_user
    ).exists()
    assert not ConversationMember.objects.filter(
        conversation__workspace=workspace, user=other_user
    ).exists()


def test_remove_member_permissions(
    auth_client, workspace, membership, other_user, user
):
    # A plain member cannot remove anyone.
    other_client = client_for(other_user)
    response = other_client.delete(f"/api/workspaces/{workspace.id}/members/{user.id}/")
    assert response.status_code == 403

    # The owner cannot be removed, even by themselves.
    response = auth_client.delete(f"/api/workspaces/{workspace.id}/members/{user.id}/")
    assert response.status_code == 400
