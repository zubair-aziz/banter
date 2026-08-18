from django.conf import settings
from rest_framework import serializers

from .models import INVITE_ROLE_CHOICES, Invitation, Workspace, WorkspaceMembership


def _absolute_file_url(context, filefield):
    if not filefield:
        return None
    url = filefield.url
    request = context.get("request")
    if request is not None:
        return request.build_absolute_uri(url)
    return url


class WorkspaceSerializer(serializers.ModelSerializer):
    image_url = serializers.SerializerMethodField()
    owner_id = serializers.IntegerField(read_only=True)
    member_count = serializers.SerializerMethodField()
    my_role = serializers.SerializerMethodField()

    class Meta:
        model = Workspace
        fields = [
            "id",
            "name",
            "slug",
            "image_url",
            "owner_id",
            "member_count",
            "my_role",
            "created_at",
        ]

    def get_image_url(self, obj):
        return _absolute_file_url(self.context, obj.image)

    def get_member_count(self, obj):
        return obj.memberships.count()

    def get_my_role(self, obj):
        request = self.context.get("request")
        if request is None or not request.user.is_authenticated:
            return None
        membership = obj.memberships.filter(user=request.user).first()
        return membership.role if membership else None


class WorkspaceCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=80)


class WorkspaceUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Workspace
        fields = ["name", "image"]
        extra_kwargs = {
            "name": {"required": False},
            "image": {"required": False, "allow_null": True},
        }


class MemberSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(source="user_id", read_only=True)
    username = serializers.CharField(source="user.username", read_only=True)
    display_name = serializers.CharField(source="user.display_name", read_only=True)
    avatar_url = serializers.SerializerMethodField()
    title = serializers.CharField(source="user.title", read_only=True)
    status_text = serializers.CharField(source="user.status_text", read_only=True)
    status_emoji = serializers.CharField(source="user.status_emoji", read_only=True)
    is_online = serializers.SerializerMethodField()

    class Meta:
        model = WorkspaceMembership
        fields = [
            "id",
            "username",
            "display_name",
            "avatar_url",
            "title",
            "status_text",
            "status_emoji",
            "role",
            "is_online",
            "joined_at",
        ]

    def get_avatar_url(self, obj):
        return _absolute_file_url(self.context, obj.user.avatar)

    def get_is_online(self, obj):
        online_ids = self.context.get("online_ids")
        if online_ids is None:
            # Imported lazily to avoid an import cycle with the realtime app.
            from realtime.presence import online_ids_sync

            online_ids = set(online_ids_sync(obj.workspace_id))
            self.context["online_ids"] = online_ids
        return obj.user_id in online_ids


class InvitationSerializer(serializers.ModelSerializer):
    link = serializers.SerializerMethodField()

    class Meta:
        model = Invitation
        fields = ["id", "email", "role", "token", "link", "created_at"]

    def get_link(self, obj):
        return f"{settings.FRONTEND_ORIGIN}/invite/{obj.token}"


class InvitationCreateSerializer(serializers.Serializer):
    email = serializers.EmailField()
    role = serializers.ChoiceField(choices=INVITE_ROLE_CHOICES, default="member")
