"""@mention parsing and notification fan-out for new messages."""

import re

from django.contrib.auth import get_user_model
from django.db.models.functions import Lower

from . import broadcast
from .models import Conversation

MENTION_RE = re.compile(r"@([a-zA-Z0-9_.\-]+)")


def extract_mention_names(content):
    """Lowercased candidate usernames parsed from message content."""
    return {name.lower() for name in MENTION_RE.findall(content or "")}


def mentioned_user_ids(message):
    """Ids of workspace members whose username is @mentioned in the message.

    Used by MessageSerializer for client-side highlighting; does not apply
    the visibility filter that notification fan-out applies.
    """
    if message.is_deleted:
        return []
    names = extract_mention_names(message.content)
    if not names:
        return []
    return list(
        get_user_model()
        .objects.annotate(uname=Lower("username"))
        .filter(
            uname__in=names,
            workspace_memberships__workspace_id=message.conversation.workspace_id,
        )
        .distinct()
        .values_list("id", flat=True)
    )


def mentioned_users(message):
    """Workspace members mentioned in the message who can see its conversation.

    Visibility: conversation member, or any workspace member for public
    channels. The sender is excluded.
    """
    names = extract_mention_names(message.content)
    if not names:
        return []
    conversation = message.conversation
    qs = (
        get_user_model()
        .objects.annotate(uname=Lower("username"))
        .filter(
            uname__in=names,
            workspace_memberships__workspace_id=conversation.workspace_id,
        )
    )
    if message.sender_id:
        qs = qs.exclude(pk=message.sender_id)
    if conversation.type != Conversation.TYPE_PUBLIC:
        qs = qs.filter(conversation_memberships__conversation=conversation)
    return list(qs.distinct())


def notify_for_message(message):
    """Create mention / thread_reply notifications for a new message and
    broadcast ``notification.created`` to each recipient's user group."""
    from notifications.models import Notification

    conversation = message.conversation
    notified_ids = set()
    for user in mentioned_users(message):
        notification = Notification.objects.create(
            user=user,
            workspace=conversation.workspace,
            type=Notification.TYPE_MENTION,
            actor=message.sender,
            conversation=conversation,
            message=message,
        )
        notified_ids.add(user.pk)
        _push(notification)

    if message.parent_id:
        parent_sender_id = message.parent.sender_id
        if (
            parent_sender_id
            and parent_sender_id != message.sender_id
            and parent_sender_id not in notified_ids
        ):
            notification = Notification.objects.create(
                user_id=parent_sender_id,
                workspace=conversation.workspace,
                type=Notification.TYPE_THREAD_REPLY,
                actor=message.sender,
                conversation=conversation,
                message=message,
            )
            _push(notification)


def _push(notification):
    from notifications.serializers import NotificationSerializer

    broadcast.to_user(
        notification.user_id,
        {
            "type": "notification.created",
            "notification": NotificationSerializer(notification).data,
        },
    )
