import uuid
from datetime import timedelta
from types import SimpleNamespace

import pytest
from django.conf import settings
from django.utils import timezone

from workspaces.models import Invitation, WorkspaceMembership

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def online_ids(monkeypatch):
    monkeypatch.setattr("realtime.presence.online_ids_sync", lambda workspace_id: [])
    return []


@pytest.fixture(autouse=True)
def broadcast_calls(monkeypatch):
    calls = []
    monkeypatch.setattr(
        "chat.broadcast.to_workspace",
        lambda workspace_id, event: calls.append((workspace_id, event)),
    )
    return calls


@pytest.fixture(autouse=True)
def email_task_calls(monkeypatch):
    calls = []
    monkeypatch.setattr(
        "workspaces.views.send_invitation_email",
        SimpleNamespace(delay=lambda invitation_id: calls.append(invitation_id)),
    )
    return calls


@pytest.fixture
def invitation(workspace, user, other_user):
    return Invitation.objects.create(
        workspace=workspace,
        email=other_user.email,
        role="member",
        invited_by=user,
    )


def test_create_invitation_is_admin_only(
    api_client, workspace, membership, other_user
):
    api_client.force_authenticate(user=other_user)
    response = api_client.post(
        f"/api/workspaces/{workspace.id}/invitations/",
        {"email": "new@example.com"},
        format="json",
    )
    assert response.status_code == 403


def test_create_invitation_returns_link_and_fires_task(
    auth_client, workspace, email_task_calls
):
    response = auth_client.post(
        f"/api/workspaces/{workspace.id}/invitations/",
        {"email": "new@example.com"},
        format="json",
    )
    assert response.status_code == 201
    data = response.json()
    assert data["email"] == "new@example.com"
    assert data["role"] == "member"
    assert data["link"] == f"{settings.FRONTEND_ORIGIN}/invite/{data['token']}"
    assert email_task_calls == [data["id"]]

    invitation = Invitation.objects.get(pk=data["id"])
    assert invitation.accepted_at is None
    assert invitation.expires_at > timezone.now() + timedelta(days=6)


def test_list_invitations_shows_only_pending(
    auth_client, api_client, workspace, membership, other_user, user, invitation
):
    Invitation.objects.create(
        workspace=workspace,
        email="expired@example.com",
        invited_by=user,
        expires_at=timezone.now() - timedelta(days=1),
    )
    Invitation.objects.create(
        workspace=workspace,
        email="accepted@example.com",
        invited_by=user,
        accepted_at=timezone.now(),
    )
    response = auth_client.get(f"/api/workspaces/{workspace.id}/invitations/")
    assert response.status_code == 200
    emails = [i["email"] for i in response.json()]
    assert emails == [invitation.email]

    api_client.force_authenticate(user=other_user)
    response = api_client.get(f"/api/workspaces/{workspace.id}/invitations/")
    assert response.status_code == 403


def test_accept_joins_workspace_and_general(
    api_client, workspace, other_user, invitation, broadcast_calls
):
    api_client.force_authenticate(user=other_user)
    response = api_client.post(
        "/api/invitations/accept/", {"token": str(invitation.token)}, format="json"
    )
    assert response.status_code == 200
    data = response.json()
    assert data["workspace"]["id"] == workspace.id
    assert data["workspace"]["my_role"] == "member"

    membership = WorkspaceMembership.objects.get(workspace=workspace, user=other_user)
    assert membership.role == "member"

    from chat.models import ConversationMember

    assert ConversationMember.objects.filter(
        conversation__workspace=workspace,
        conversation__name="general",
        user=other_user,
    ).exists()

    invitation.refresh_from_db()
    assert invitation.accepted_at is not None

    assert len(broadcast_calls) == 1
    workspace_id, event = broadcast_calls[0]
    assert workspace_id == workspace.id
    assert event["type"] == "workspace.member.joined"
    assert event["member"]["id"] == other_user.id
    assert event["member"]["role"] == "member"


def test_accept_expired_invitation_returns_400(
    api_client, workspace, other_user, user
):
    expired = Invitation.objects.create(
        workspace=workspace,
        email=other_user.email,
        invited_by=user,
        expires_at=timezone.now() - timedelta(minutes=1),
    )
    api_client.force_authenticate(user=other_user)
    response = api_client.post(
        "/api/invitations/accept/", {"token": str(expired.token)}, format="json"
    )
    assert response.status_code == 400
    assert not WorkspaceMembership.objects.filter(
        workspace=workspace, user=other_user
    ).exists()


def test_accept_is_idempotent(
    api_client, workspace, other_user, invitation, broadcast_calls
):
    api_client.force_authenticate(user=other_user)
    first = api_client.post(
        "/api/invitations/accept/", {"token": str(invitation.token)}, format="json"
    )
    second = api_client.post(
        "/api/invitations/accept/", {"token": str(invitation.token)}, format="json"
    )
    assert first.status_code == 200
    assert second.status_code == 200
    assert (
        WorkspaceMembership.objects.filter(
            workspace=workspace, user=other_user
        ).count()
        == 1
    )
    assert len(broadcast_calls) == 1


def test_accept_unknown_or_malformed_token_returns_404(api_client, other_user):
    api_client.force_authenticate(user=other_user)
    response = api_client.post(
        "/api/invitations/accept/", {"token": str(uuid.uuid4())}, format="json"
    )
    assert response.status_code == 404

    response = api_client.post(
        "/api/invitations/accept/", {"token": "not-a-uuid"}, format="json"
    )
    assert response.status_code == 404


def test_accept_requires_authentication(api_client, invitation):
    response = api_client.post(
        "/api/invitations/accept/", {"token": str(invitation.token)}, format="json"
    )
    assert response.status_code == 401
