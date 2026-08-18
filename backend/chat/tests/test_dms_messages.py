import pytest

from chat.models import ConversationMember, Message
from workspaces.models import WorkspaceMembership

pytestmark = pytest.mark.django_db


def _post_message(client, conversation_id, content, **extra):
    payload = {"content": content, **extra}
    return client.post(
        f"/api/conversations/{conversation_id}/messages/", payload, format="json"
    )


def test_dm_get_or_create_dedupe(auth_client, workspace, other_user, membership):
    url = f"/api/workspaces/{workspace.id}/dms/"
    first = auth_client.post(url, {"user_ids": [other_user.id]}, format="json")
    assert first.status_code == 201
    body = first.json()
    assert body["type"] == "dm"
    assert [u["id"] for u in body["other_users"]] == [other_user.id]

    second = auth_client.post(url, {"user_ids": [other_user.id]}, format="json")
    assert second.status_code == 200
    assert second.json()["id"] == body["id"]


def test_group_dm(
    auth_client, workspace, other_user, membership, django_user_model
):
    carol = django_user_model.objects.create_user(
        username="carol",
        email="carol@example.com",
        password="pass12345",
        display_name="Carol",
    )
    WorkspaceMembership.objects.create(workspace=workspace, user=carol, role="member")
    response = auth_client.post(
        f"/api/workspaces/{workspace.id}/dms/",
        {"user_ids": [other_user.id, carol.id]},
        format="json",
    )
    assert response.status_code == 201
    body = response.json()
    assert body["type"] == "group_dm"
    assert body["member_count"] == 3
    assert {u["id"] for u in body["other_users"]} == {other_user.id, carol.id}


def test_dm_requires_workspace_members(auth_client, workspace, django_user_model):
    outsider = django_user_model.objects.create_user(
        username="mallory", email="mallory@example.com", password="pass12345"
    )
    response = auth_client.post(
        f"/api/workspaces/{workspace.id}/dms/",
        {"user_ids": [outsider.id]},
        format="json",
    )
    assert response.status_code == 400


def test_post_message_and_list(auth_client, general):
    posted = _post_message(auth_client, general.id, "Hello world")
    assert posted.status_code == 201
    body = posted.json()
    assert body["content"] == "Hello world"
    assert body["conversation_id"] == general.id

    listing = auth_client.get(f"/api/conversations/{general.id}/messages/")
    assert listing.status_code == 200
    data = listing.json()
    assert data["has_more"] is False
    assert [m["id"] for m in data["results"]] == [body["id"]]


def test_post_message_requires_content_or_attachments(auth_client, general):
    response = _post_message(auth_client, general.id, "   ")
    assert response.status_code == 400


def test_message_pagination(auth_client, general):
    ids = [
        _post_message(auth_client, general.id, f"message {i}").json()["id"]
        for i in range(3)
    ]
    page1 = auth_client.get(
        f"/api/conversations/{general.id}/messages/?limit=2"
    ).json()
    assert page1["has_more"] is True
    assert [m["id"] for m in page1["results"]] == [ids[2], ids[1]]

    cursor = page1["results"][-1]["id"]
    page2 = auth_client.get(
        f"/api/conversations/{general.id}/messages/?limit=2&before={cursor}"
    ).json()
    assert page2["has_more"] is False
    assert [m["id"] for m in page2["results"]] == [ids[0]]


def test_auto_join_on_posting_to_public_channel(
    bob_client, membership, general, other_user
):
    assert not ConversationMember.objects.filter(
        conversation=general, user=other_user
    ).exists()
    response = _post_message(bob_client, general.id, "Sneaking in")
    assert response.status_code == 201
    assert ConversationMember.objects.filter(
        conversation=general, user=other_user
    ).exists()


def test_thread_reply_updates_parent_and_replies_endpoint(auth_client, general):
    parent_id = _post_message(auth_client, general.id, "Thread root").json()["id"]
    reply = _post_message(
        auth_client, general.id, "First reply", parent_id=parent_id
    )
    assert reply.status_code == 201
    assert reply.json()["parent_id"] == parent_id

    listing = auth_client.get(f"/api/conversations/{general.id}/messages/").json()
    parent = next(m for m in listing["results"] if m["id"] == parent_id)
    assert parent["reply_count"] == 1
    assert parent["last_reply_at"] is not None

    replies = auth_client.get(f"/api/messages/{parent_id}/replies/")
    assert replies.status_code == 200
    body = replies.json()
    assert body["parent"]["id"] == parent_id
    assert [r["content"] for r in body["results"]] == ["First reply"]


def test_reply_to_reply_rejected(auth_client, general):
    parent_id = _post_message(auth_client, general.id, "root").json()["id"]
    reply_id = _post_message(
        auth_client, general.id, "reply", parent_id=parent_id
    ).json()["id"]
    nested = _post_message(auth_client, general.id, "nested", parent_id=reply_id)
    assert nested.status_code == 400


def test_edit_message_only_sender(auth_client, bob_client, membership, general):
    message_id = _post_message(auth_client, general.id, "Original").json()["id"]

    forbidden = bob_client.patch(
        f"/api/messages/{message_id}/", {"content": "Hacked"}, format="json"
    )
    assert forbidden.status_code == 403

    edited = auth_client.patch(
        f"/api/messages/{message_id}/", {"content": "Fixed typo"}, format="json"
    )
    assert edited.status_code == 200
    body = edited.json()
    assert body["content"] == "Fixed typo"
    assert body["edited_at"] is not None


def test_soft_delete_message(auth_client, general):
    message_id = _post_message(auth_client, general.id, "Oops").json()["id"]
    deleted = auth_client.delete(f"/api/messages/{message_id}/")
    assert deleted.status_code == 204

    message = Message.objects.get(pk=message_id)
    assert message.is_deleted is True
    assert message.content == ""
    assert message.deleted_at is not None

    listing = auth_client.get(f"/api/conversations/{general.id}/messages/").json()
    row = next(m for m in listing["results"] if m["id"] == message_id)
    assert row["is_deleted"] is True
    assert row["content"] == ""


def test_delete_reply_decrements_reply_count(auth_client, general):
    parent_id = _post_message(auth_client, general.id, "root").json()["id"]
    reply_id = _post_message(
        auth_client, general.id, "reply", parent_id=parent_id
    ).json()["id"]
    assert Message.objects.get(pk=parent_id).reply_count == 1

    auth_client.delete(f"/api/messages/{reply_id}/")
    parent = Message.objects.get(pk=parent_id)
    assert parent.reply_count == 0
    assert parent.last_reply_at is None
