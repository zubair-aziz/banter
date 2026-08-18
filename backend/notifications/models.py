from django.conf import settings
from django.db import models


class Notification(models.Model):
    TYPE_MENTION = "mention"
    TYPE_THREAD_REPLY = "thread_reply"
    TYPE_CHANNEL_ADDED = "channel_added"
    TYPE_CHOICES = [
        (TYPE_MENTION, "Mention"),
        (TYPE_THREAD_REPLY, "Thread reply"),
        (TYPE_CHANNEL_ADDED, "Added to channel"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    workspace = models.ForeignKey(
        "workspaces.Workspace", on_delete=models.CASCADE, related_name="notifications"
    )
    type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    conversation = models.ForeignKey(
        "chat.Conversation",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    message = models.ForeignKey(
        "chat.Message",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="notifications",
    )
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["user", "is_read"])]

    def __str__(self):
        return f"{self.type} for user {self.user_id}"
