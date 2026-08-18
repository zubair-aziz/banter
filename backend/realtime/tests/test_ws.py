"""WebSocket tests run against the full ASGI stack (config.asgi.application).

They exercise the JWT middleware, the WorkspaceConsumer group wiring, and the
``chat.broadcast`` helpers end-to-end over the real Redis channel layer.
"""

import pytest
from asgiref.sync import sync_to_async
from channels.db import database_sync_to_async
from channels.testing import WebsocketCommunicator
from rest_framework_simplejwt.tokens import AccessToken

from config.asgi import application

pytestmark = pytest.mark.django_db(transaction=True)


def _token_for(user):
    return str(AccessToken.for_user(user))


def _path(workspace, token):
    return f"/ws/workspaces/{workspace.id}/?token={token}"


@database_sync_to_async
def _get_general(workspace):
    from chat.models import Conversation

    return Conversation.objects.get(workspace=workspace, type="public", name="general")


@database_sync_to_async
def _create_public_channel(workspace, name):
    from chat.models import Conversation

    return Conversation.objects.create(workspace=workspace, type="public", name=name)


async def _connect(workspace, user):
    communicator = WebsocketCommunicator(
        application, _path(workspace, _token_for(user))
    )
    connected, _ = await communicator.connect(timeout=5)
    assert connected
    ready = await communicator.receive_json_from(timeout=5)
    assert ready["type"] == "ready"
    return communicator, ready


async def _receive_until(communicator, event_type, attempts=5):
    # Skips unrelated frames (e.g. our own presence broadcast) until the
    # expected event type arrives.
    for _ in range(attempts):
        event = await communicator.receive_json_from(timeout=5)
        if event.get("type") == event_type:
            return event
    raise AssertionError(f"never received an event of type {event_type!r}")


async def test_member_connects_and_receives_ready(user, workspace):
    communicator, ready = await _connect(workspace, user)
    assert user.id in ready["online_user_ids"]
    await communicator.disconnect()


async def test_invalid_token_is_rejected_with_4403(workspace):
    communicator = WebsocketCommunicator(
        application, _path(workspace, "not-a-valid-token")
    )
    connected, code = await communicator.connect(timeout=5)
    assert connected is False
    assert code == 4403
    await communicator.disconnect()


async def test_non_member_is_rejected_with_4403(workspace, other_user):
    communicator = WebsocketCommunicator(
        application, _path(workspace, _token_for(other_user))
    )
    connected, code = await communicator.connect(timeout=5)
    assert connected is False
    assert code == 4403
    await communicator.disconnect()


async def test_broadcast_delivers_message_created_to_member(user, workspace):
    from chat.broadcast import to_conversation

    general = await _get_general(workspace)
    communicator, _ = await _connect(workspace, user)

    event = {
        "type": "message.created",
        "message": {"id": 12345, "conversation_id": general.id, "content": "hi"},
    }
    await sync_to_async(to_conversation)(general.id, event)

    received = await _receive_until(communicator, "message.created")
    assert received == event
    await communicator.disconnect()


async def test_typing_round_trip(user, workspace):
    general = await _get_general(workspace)
    communicator, _ = await _connect(workspace, user)

    await communicator.send_json_to({"type": "typing", "conversation_id": general.id})
    event = await _receive_until(communicator, "typing")
    assert event["conversation_id"] == general.id
    assert event["user"]["id"] == user.id
    assert event["user"]["username"] == user.username
    await communicator.disconnect()


async def test_ping_answers_pong_and_subscribe_joins_new_channel(user, workspace):
    from chat.broadcast import to_conversation

    channel = await _create_public_channel(workspace, "announcements")
    communicator, _ = await _connect(workspace, user)

    await communicator.send_json_to({"type": "ping"})
    pong = await _receive_until(communicator, "pong")
    assert pong == {"type": "pong"}

    # The consumer processes frames in order, so a pong after the subscribe
    # frame guarantees the group_add has completed before we broadcast.
    await communicator.send_json_to(
        {"type": "subscribe", "conversation_id": channel.id}
    )
    await communicator.send_json_to({"type": "ping"})
    await _receive_until(communicator, "pong")

    event = {
        "type": "message.created",
        "message": {"id": 1, "conversation_id": channel.id, "content": "hello"},
    }
    await sync_to_async(to_conversation)(channel.id, event)

    received = await _receive_until(communicator, "message.created")
    assert received == event
    await communicator.disconnect()
