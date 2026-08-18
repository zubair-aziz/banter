from rest_framework import serializers

from chat.serializers import UserLiteSerializer

from .models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    actor = UserLiteSerializer(read_only=True)
    workspace_id = serializers.IntegerField(read_only=True)
    conversation_id = serializers.IntegerField(read_only=True, allow_null=True)
    message_id = serializers.IntegerField(read_only=True, allow_null=True)
    message_preview = serializers.SerializerMethodField()

    class Meta:
        model = Notification
        fields = [
            "id",
            "type",
            "actor",
            "workspace_id",
            "conversation_id",
            "message_id",
            "message_preview",
            "is_read",
            "created_at",
        ]

    def get_message_preview(self, obj):
        message = obj.message
        if message is None or message.is_deleted or not message.content:
            return ""
        return message.content[:140]
