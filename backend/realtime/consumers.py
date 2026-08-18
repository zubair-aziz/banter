"""WebSocket consumer for a workspace connection (spec §5).

One connection per (client, workspace). Non-members and anonymous users are
rejected with close code 4403. On connect the consumer joins the workspace
group, its user group, and the conv group of every conversation the user is a
member of, then sends ``{"type": "ready", "online_user_ids": [...]}``.

All server-side broadcasts arrive as ``{"type": "forward.event", "event": {...}}``
group messages and are forwarded verbatim to the client by ``forward_event``.
"""

import json

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from realtime import presence


def _as_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


class WorkspaceConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        self.user = self.scope.get("user")
        self.workspace_id = int(self.scope["url_route"]["kwargs"]["workspace_id"])
        self.joined = False
        self.conv_groups = set()

        if self.user is None or not self.user.is_authenticated:
            await self.close(code=4403)
            return
        if not await self._is_workspace_member():
            await self.close(code=4403)
            return

        self.workspace_group = f"workspace_{self.workspace_id}"
        self.user_group = f"user_{self.user.id}"

        await self.accept()

        await self.channel_layer.group_add(self.workspace_group, self.channel_name)
        await self.channel_layer.group_add(self.user_group, self.channel_name)
        for conversation_id in await self._member_conversation_ids():
            group = f"conv_{conversation_id}"
            self.conv_groups.add(group)
            await self.channel_layer.group_add(group, self.channel_name)
        self.joined = True

        came_online = await presence.connect(self.workspace_id, self.user.id)
        if came_online:
            await self._broadcast_presence("online")

        await self.send_json(
            {
                "type": "ready",
                "online_user_ids": await presence.online_ids(self.workspace_id),
            }
        )

    async def disconnect(self, code):
        if not getattr(self, "joined", False):
            return
        await self.channel_layer.group_discard(self.workspace_group, self.channel_name)
        await self.channel_layer.group_discard(self.user_group, self.channel_name)
        for group in self.conv_groups:
            await self.channel_layer.group_discard(group, self.channel_name)
        went_offline = await presence.disconnect(self.workspace_id, self.user.id)
        if went_offline:
            await self._broadcast_presence("offline")

    async def receive_json(self, content, **kwargs):
        if not isinstance(content, dict):
            return
        message_type = content.get("type")
        if message_type == "ping":
            await presence.touch(self.workspace_id, self.user.id)
            await self.send_json({"type": "pong"})
        elif message_type == "typing":
            await self._handle_typing(content)
        elif message_type == "subscribe":
            await self._handle_subscribe(content)
        elif message_type == "unsubscribe":
            await self._handle_unsubscribe(content)

    async def forward_event(self, message):
        """Send a ``{"type": "forward.event", "event": {...}}`` group message verbatim."""
        await self.send_json(message["event"])

    # -- client message handlers --------------------------------------------

    async def _handle_typing(self, content):
        conversation_id = _as_int(content.get("conversation_id"))
        if conversation_id is None:
            return
        if not await self._may_see_conversation(conversation_id):
            return
        await self.channel_layer.group_send(
            f"conv_{conversation_id}",
            {
                "type": "forward.event",
                "event": {
                    "type": "typing",
                    "conversation_id": conversation_id,
                    "user": self._user_lite(),
                },
            },
        )

    async def _handle_subscribe(self, content):
        conversation_id = _as_int(content.get("conversation_id"))
        if conversation_id is None:
            return
        if not await self._may_see_conversation(conversation_id):
            return
        group = f"conv_{conversation_id}"
        if group not in self.conv_groups:
            self.conv_groups.add(group)
            await self.channel_layer.group_add(group, self.channel_name)

    async def _handle_unsubscribe(self, content):
        conversation_id = _as_int(content.get("conversation_id"))
        if conversation_id is None:
            return
        group = f"conv_{conversation_id}"
        self.conv_groups.discard(group)
        await self.channel_layer.group_discard(group, self.channel_name)

    # -- helpers --------------------------------------------------------------

    async def _broadcast_presence(self, status):
        await self.channel_layer.group_send(
            self.workspace_group,
            {
                "type": "forward.event",
                "event": {
                    "type": "presence",
                    "user_id": self.user.id,
                    "status": status,
                },
            },
        )

    def _user_lite(self):
        avatar = self.user.avatar
        return {
            "id": self.user.id,
            "username": self.user.username,
            "display_name": self.user.display_name,
            "avatar_url": self._absolute_url(avatar.url) if avatar else None,
        }

    def _absolute_url(self, path):
        headers = dict(self.scope.get("headers") or [])
        host = headers.get(b"host", b"localhost").decode("latin1")
        scheme = "https" if self.scope.get("scheme") == "wss" else "http"
        return f"{scheme}://{host}{path}"

    @database_sync_to_async
    def _is_workspace_member(self):
        from workspaces.models import WorkspaceMembership

        return WorkspaceMembership.objects.filter(
            workspace_id=self.workspace_id, user_id=self.user.id
        ).exists()

    @database_sync_to_async
    def _member_conversation_ids(self):
        from chat.models import ConversationMember

        return list(
            ConversationMember.objects.filter(
                user_id=self.user.id,
                conversation__workspace_id=self.workspace_id,
            ).values_list("conversation_id", flat=True)
        )

    @database_sync_to_async
    def _may_see_conversation(self, conversation_id):
        from django.db.models import Q

        from chat.models import Conversation

        return (
            Conversation.objects.filter(
                id=conversation_id, workspace_id=self.workspace_id
            )
            .filter(Q(type="public") | Q(members__user_id=self.user.id))
            .exists()
        )

    @classmethod
    async def decode_json(cls, text_data):
        try:
            return json.loads(text_data)
        except json.JSONDecodeError:
            return {}
