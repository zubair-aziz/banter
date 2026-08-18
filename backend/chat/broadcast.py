"""Channel-layer broadcast helpers.

Every event is wrapped as ``{"type": "forward.event", "event": {...}}``.
The realtime consumer implements a ``forward_event`` handler that sends
``event`` verbatim to the connected client.
"""

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer


def _group_send(group, event):
    channel_layer = get_channel_layer()
    if channel_layer is None:
        return
    async_to_sync(channel_layer.group_send)(
        group, {"type": "forward.event", "event": event}
    )


def to_conversation(conversation_id, event):
    _group_send(f"conv_{conversation_id}", event)


def to_workspace(workspace_id, event):
    _group_send(f"workspace_{workspace_id}", event)


def to_user(user_id, event):
    _group_send(f"user_{user_id}", event)
