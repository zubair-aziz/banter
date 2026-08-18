import re

from django.contrib.auth import get_user_model
from rest_framework import serializers

from .mentions import mentioned_user_ids
from .models import Attachment, Conversation, Message, Pin

User = get_user_model()

CHANNEL_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,79}$")


class UserLiteSerializer(serializers.ModelSerializer):
    avatar_url = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "username", "display_name", "avatar_url"]

    def get_avatar_url(self, obj):
        if not obj.avatar:
            return None
        url = obj.avatar.url
        request = self.context.get("request")
        return request.build_absolute_uri(url) if request else url


class UserPublicSerializer(UserLiteSerializer):
    class Meta(UserLiteSerializer.Meta):
        fields = UserLiteSerializer.Meta.fields + [
            "title",
            "status_text",
            "status_emoji",
            "timezone",
            "last_seen_at",
        ]


class AttachmentSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()

    class Meta:
        model = Attachment
        fields = [
            "id",
            "url",
            "original_name",
            "content_type",
            "size",
            "image_width",
            "image_height",
        ]

    def get_url(self, obj):
        if not obj.file:
            return None
        url = obj.file.url
        request = self.context.get("request")
        return request.build_absolute_uri(url) if request else url


def build_reaction_groups(reactions, context):
    """Group Reaction rows (ordered by created_at) into the API shape
    [{emoji, count, users: [UserLite]}]."""
    order = []
    grouped = {}
    for reaction in reactions:
        if reaction.emoji not in grouped:
            grouped[reaction.emoji] = []
            order.append(reaction.emoji)
        grouped[reaction.emoji].append(reaction.user)
    return [
        {
            "emoji": emoji,
            "count": len(grouped[emoji]),
            "users": UserLiteSerializer(grouped[emoji], many=True, context=context).data,
        }
        for emoji in order
    ]


class MessageSerializer(serializers.ModelSerializer):
    conversation_id = serializers.IntegerField(read_only=True)
    parent_id = serializers.IntegerField(read_only=True)
    sender = UserLiteSerializer(read_only=True)
    content = serializers.SerializerMethodField()
    reactions = serializers.SerializerMethodField()
    attachments = AttachmentSerializer(many=True, read_only=True)
    mentioned_user_ids = serializers.SerializerMethodField()

    class Meta:
        model = Message
        fields = [
            "id",
            "conversation_id",
            "parent_id",
            "sender",
            "content",
            "created_at",
            "edited_at",
            "is_deleted",
            "reply_count",
            "last_reply_at",
            "reactions",
            "attachments",
            "mentioned_user_ids",
        ]

    def get_content(self, obj):
        return "" if obj.is_deleted else obj.content

    def get_reactions(self, obj):
        return build_reaction_groups(obj.reactions.all(), self.context)

    def get_mentioned_user_ids(self, obj):
        return mentioned_user_ids(obj)


class MessageWithConversationSerializer(MessageSerializer):
    conversation = serializers.SerializerMethodField()

    class Meta(MessageSerializer.Meta):
        fields = MessageSerializer.Meta.fields + ["conversation"]

    def get_conversation(self, obj):
        conversation = obj.conversation
        return {
            "id": conversation.id,
            "name": conversation.name,
            "type": conversation.type,
        }


class ConversationSerializer(serializers.ModelSerializer):
    workspace_id = serializers.IntegerField(read_only=True)
    created_by = UserLiteSerializer(read_only=True)
    member_count = serializers.IntegerField(read_only=True)
    is_member = serializers.BooleanField(read_only=True)
    unread_count = serializers.IntegerField(read_only=True)
    last_message_at = serializers.DateTimeField(read_only=True, allow_null=True)
    other_users = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = [
            "id",
            "workspace_id",
            "type",
            "name",
            "topic",
            "description",
            "is_archived",
            "created_by",
            "created_at",
            "member_count",
            "is_member",
            "unread_count",
            "last_message_at",
            "other_users",
        ]

    def get_other_users(self, obj):
        if obj.type not in (Conversation.TYPE_DM, Conversation.TYPE_GROUP_DM):
            return []
        request = self.context.get("request")
        me_id = (
            request.user.id
            if request is not None and request.user.is_authenticated
            else None
        )
        users = [m.user for m in obj.members.all() if m.user_id != me_id]
        return UserLiteSerializer(users, many=True, context=self.context).data


class MemberLiteSerializer(serializers.Serializer):
    """UserLite + joined_at, built from a ConversationMember row."""

    def to_representation(self, instance):
        data = UserLiteSerializer(instance.user, context=self.context).data
        data["joined_at"] = serializers.DateTimeField().to_representation(
            instance.joined_at
        )
        return data


class PinSerializer(serializers.ModelSerializer):
    message = MessageSerializer(read_only=True)
    pinned_by = UserLiteSerializer(read_only=True)

    class Meta:
        model = Pin
        fields = ["id", "message", "pinned_by", "created_at"]


class ChannelCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=80)
    type = serializers.ChoiceField(
        choices=[Conversation.TYPE_PUBLIC, Conversation.TYPE_PRIVATE]
    )
    description = serializers.CharField(required=False, allow_blank=True, default="")

    def validate_name(self, value):
        if not CHANNEL_NAME_RE.match(value):
            raise serializers.ValidationError(
                "Channel names must start with a lowercase letter or number and may "
                "only contain lowercase letters, numbers, hyphens and underscores."
            )
        workspace = self.context["workspace"]
        if Conversation.objects.filter(
            workspace=workspace, type__in=Conversation.CHANNEL_TYPES, name=value
        ).exists():
            raise serializers.ValidationError(
                "A channel with this name already exists."
            )
        return value


class ChannelUpdateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=80, required=False)
    topic = serializers.CharField(max_length=250, required=False, allow_blank=True)
    description = serializers.CharField(required=False, allow_blank=True)
    is_archived = serializers.BooleanField(required=False)

    def validate_name(self, value):
        if not CHANNEL_NAME_RE.match(value):
            raise serializers.ValidationError(
                "Channel names must start with a lowercase letter or number and may "
                "only contain lowercase letters, numbers, hyphens and underscores."
            )
        conversation = self.context["conversation"]
        if (
            Conversation.objects.filter(
                workspace_id=conversation.workspace_id,
                type__in=Conversation.CHANNEL_TYPES,
                name=value,
            )
            .exclude(pk=conversation.pk)
            .exists()
        ):
            raise serializers.ValidationError(
                "A channel with this name already exists."
            )
        return value


class UserIdsSerializer(serializers.Serializer):
    user_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1), allow_empty=False
    )
