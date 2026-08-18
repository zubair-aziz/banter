import pytest

from notifications.models import Notification

pytestmark = pytest.mark.django_db


def _notification(user, workspace, actor, **overrides):
    defaults = {"type": Notification.TYPE_MENTION}
    defaults.update(overrides)
    return Notification.objects.create(
        user=user, workspace=workspace, actor=actor, **defaults
    )


def test_list_mine_only_newest_first(
    auth_client, user, other_user, workspace, membership
):
    first = _notification(user, workspace, other_user)
    second = _notification(
        user, workspace, other_user, type=Notification.TYPE_THREAD_REPLY
    )
    _notification(other_user, workspace, user)

    response = auth_client.get("/api/notifications/")
    assert response.status_code == 200
    body = response.json()
    assert [n["id"] for n in body] == [second.id, first.id]
    assert body[0]["actor"]["username"] == "bob"
    assert body[0]["workspace_id"] == workspace.id
    assert body[0]["message_preview"] == ""


def test_list_filters_unread_and_workspace(
    auth_client, user, other_user, workspace, membership
):
    unread = _notification(user, workspace, other_user)
    _notification(user, workspace, other_user, is_read=True)

    response = auth_client.get("/api/notifications/", {"unread": "1"})
    assert [n["id"] for n in response.json()] == [unread.id]

    response = auth_client.get(
        "/api/notifications/", {"workspace": workspace.id, "unread": "1"}
    )
    assert [n["id"] for n in response.json()] == [unread.id]

    response = auth_client.get("/api/notifications/", {"workspace": workspace.id + 999})
    assert response.json() == []


def test_mark_read(auth_client, user, other_user, workspace):
    notification = _notification(user, workspace, other_user)
    response = auth_client.post(f"/api/notifications/{notification.id}/read/")
    assert response.status_code == 200
    assert response.json() == {"id": notification.id, "is_read": True}
    notification.refresh_from_db()
    assert notification.is_read is True


def test_cannot_mark_someone_elses_notification(
    auth_client, user, other_user, workspace
):
    notification = _notification(other_user, workspace, user)
    response = auth_client.post(f"/api/notifications/{notification.id}/read/")
    assert response.status_code == 404
    notification.refresh_from_db()
    assert notification.is_read is False


def test_read_all(auth_client, user, other_user, workspace):
    for _ in range(3):
        _notification(user, workspace, other_user)
    _notification(user, workspace, other_user, is_read=True)

    response = auth_client.post(
        "/api/notifications/read_all/", {"workspace": workspace.id}, format="json"
    )
    assert response.status_code == 200
    assert response.json() == {"updated": 3}
    assert not Notification.objects.filter(user=user, is_read=False).exists()
