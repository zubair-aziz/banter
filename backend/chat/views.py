from django.contrib.auth import get_user_model
from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from django.db import DatabaseError
from django.db.models import (
    Count,
    Exists,
    F,
    IntegerField,
    OuterRef,
    Prefetch,
    Q,
    Subquery,
    Value,
)
from django.db.models.functions import Coalesce
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from PIL import Image
from rest_framework import status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.fields import DateTimeField as DRFDateTimeField
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from notifications.models import Notification
from notifications.serializers import NotificationSerializer
from workspaces.models import Workspace, WorkspaceMembership

from . import broadcast, mentions
from .models import (
    Attachment,
    Conversation,
    ConversationMember,
    Message,
    Pin,
    Reaction,
    SavedItem,
)
from .serializers import (
    AttachmentSerializer,
    ChannelCreateSerializer,
    ChannelUpdateSerializer,
    ConversationSerializer,
    MemberLiteSerializer,
    MessageSerializer,
    MessageWithConversationSerializer,
    PinSerializer,
    UserIdsSerializer,
    UserLiteSerializer,
    UserPublicSerializer,
    build_reaction_groups,
)

User = get_user_model()

MAX_UPLOAD_SIZE = 20 * 1024 * 1024


def iso_datetime(value):
    return DRFDateTimeField().to_representation(value)


def workspace_or_404(user, workspace_id):
    workspace = get_object_or_404(Workspace, pk=workspace_id)
    if not WorkspaceMembership.objects.filter(workspace=workspace, user=user).exists():
        raise Http404
    return workspace


def is_workspace_admin(user, workspace):
    return WorkspaceMembership.objects.filter(
        workspace=workspace, user=user, role__in=("admin", "owner")
    ).exists()


def can_see_conversation(user, conversation):
    if ConversationMember.objects.filter(
        conversation=conversation, user=user
    ).exists():
        return True
    return conversation.type == Conversation.TYPE_PUBLIC and (
        WorkspaceMembership.objects.filter(
            workspace_id=conversation.workspace_id, user=user
        ).exists()
    )


def visible_conversation_or_404(user, pk):
    conversation = get_object_or_404(
        Conversation.objects.select_related("workspace"), pk=pk
    )
    if not can_see_conversation(user, conversation):
        raise Http404
    return conversation


def is_conversation_member(user, conversation):
    return ConversationMember.objects.filter(
        conversation=conversation, user=user
    ).exists()


def visible_conversations(workspace, user):
    member_conversation_ids = ConversationMember.objects.filter(
        user=user, conversation__workspace=workspace
    ).values("conversation_id")
    return Conversation.objects.filter(workspace=workspace).filter(
        Q(type=Conversation.TYPE_PUBLIC) | Q(pk__in=member_conversation_ids)
    )


def annotate_conversations(qs, user):
    my_membership = ConversationMember.objects.filter(
        conversation=OuterRef("pk"), user=user
    )
    member_count_sq = (
        ConversationMember.objects.filter(conversation=OuterRef("pk"))
        .order_by()
        .values("conversation")
        .annotate(n=Count("pk"))
        .values("n")[:1]
    )
    last_message_sq = (
        Message.objects.filter(conversation=OuterRef("pk"))
        .order_by("-created_at")
        .values("created_at")[:1]
    )
    unread_sq = (
        Message.objects.filter(
            conversation=OuterRef("pk"),
            parent__isnull=True,
            is_deleted=False,
            conversation__members__user=user,
            created_at__gt=F("conversation__members__last_read_at"),
        )
        .exclude(sender=user)
        .order_by()
        .values("conversation")
        .annotate(n=Count("pk", distinct=True))
        .values("n")[:1]
    )
    return (
        qs.annotate(
            member_count=Coalesce(
                Subquery(member_count_sq, output_field=IntegerField()), Value(0)
            ),
            is_member=Exists(my_membership),
            unread_count=Coalesce(
                Subquery(unread_sq, output_field=IntegerField()), Value(0)
            ),
            last_message_at=Subquery(last_message_sq),
        )
        .select_related("created_by")
        .prefetch_related(
            Prefetch(
                "members",
                queryset=ConversationMember.objects.select_related("user").order_by(
                    "joined_at"
                ),
            )
        )
    )


def conversation_payload(conversation_id, user, request):
    conversation = annotate_conversations(
        Conversation.objects.filter(pk=conversation_id), user
    ).get()
    return ConversationSerializer(conversation, context={"request": request}).data


def message_qs():
    return Message.objects.select_related(
        "sender", "conversation", "parent"
    ).prefetch_related(
        Prefetch(
            "reactions",
            queryset=Reaction.objects.select_related("user").order_by("created_at"),
        ),
        Prefetch("attachments", queryset=Attachment.objects.order_by("id")),
    )


def visible_message_or_404(user, pk):
    message = get_object_or_404(message_qs(), pk=pk)
    if not can_see_conversation(user, message.conversation):
        raise Http404
    return message


def refresh_thread_meta(parent):
    replies = parent.replies.filter(is_deleted=False)
    parent.reply_count = replies.count()
    parent.last_reply_at = (
        replies.order_by("-created_at").values_list("created_at", flat=True).first()
    )
    parent.save(update_fields=["reply_count", "last_reply_at"])


def parse_int(value, field, message="A valid integer is required."):
    try:
        return int(value)
    except (TypeError, ValueError):
        raise ValidationError({field: [message]})


def broadcast_member_joined(conversation, user, request):
    broadcast.to_conversation(
        conversation.pk,
        {
            "type": "member.joined",
            "conversation_id": conversation.pk,
            "user": UserLiteSerializer(user, context={"request": request}).data,
        },
    )


class ConversationListCreateView(APIView):
    def get(self, request, workspace_id):
        workspace = workspace_or_404(request.user, workspace_id)
        qs = visible_conversations(workspace, request.user)
        if request.query_params.get("archived") != "1":
            qs = qs.filter(is_archived=False)
        qs = annotate_conversations(qs, request.user).order_by("type", "name", "id")
        data = ConversationSerializer(qs, many=True, context={"request": request}).data
        return Response(data)

    def post(self, request, workspace_id):
        workspace = workspace_or_404(request.user, workspace_id)
        serializer = ChannelCreateSerializer(
            data=request.data, context={"workspace": workspace}
        )
        serializer.is_valid(raise_exception=True)
        conversation = Conversation.objects.create(
            workspace=workspace,
            type=serializer.validated_data["type"],
            name=serializer.validated_data["name"],
            description=serializer.validated_data.get("description", ""),
            created_by=request.user,
        )
        ConversationMember.objects.create(conversation=conversation, user=request.user)
        data = conversation_payload(conversation.pk, request.user, request)
        event = {"type": "conversation.created", "conversation": data}
        if conversation.type == Conversation.TYPE_PUBLIC:
            broadcast.to_workspace(workspace.pk, event)
        else:
            broadcast.to_user(request.user.pk, event)
        return Response(data, status=status.HTTP_201_CREATED)


class DmView(APIView):
    def post(self, request, workspace_id):
        workspace = workspace_or_404(request.user, workspace_id)
        serializer = UserIdsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        participant_ids = set(serializer.validated_data["user_ids"])
        participant_ids.add(request.user.pk)
        others = participant_ids - {request.user.pk}
        if not others:
            raise ValidationError(
                {"user_ids": ["Include at least one other user."]}
            )
        member_count = WorkspaceMembership.objects.filter(
            workspace=workspace, user_id__in=participant_ids
        ).count()
        if member_count != len(participant_ids):
            raise ValidationError(
                {"user_ids": ["All users must be members of this workspace."]}
            )
        dm_key = Conversation.build_dm_key(workspace.pk, participant_ids)
        conversation_type = (
            Conversation.TYPE_DM if len(others) == 1 else Conversation.TYPE_GROUP_DM
        )
        conversation, created = Conversation.objects.get_or_create(
            dm_key=dm_key,
            defaults={
                "workspace": workspace,
                "type": conversation_type,
                "created_by": request.user,
            },
        )
        if created:
            ConversationMember.objects.bulk_create(
                [
                    ConversationMember(conversation=conversation, user_id=user_id)
                    for user_id in sorted(participant_ids)
                ]
            )
        data = conversation_payload(conversation.pk, request.user, request)
        if created:
            event = {"type": "conversation.created", "conversation": data}
            for user_id in participant_ids:
                broadcast.to_user(user_id, event)
        return Response(
            data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class ConversationDetailView(APIView):
    def get(self, request, pk):
        conversation = visible_conversation_or_404(request.user, pk)
        return Response(conversation_payload(conversation.pk, request.user, request))

    def patch(self, request, pk):
        conversation = visible_conversation_or_404(request.user, pk)
        if conversation.type not in Conversation.CHANNEL_TYPES:
            raise ValidationError({"detail": "Only channels can be updated."})
        if not is_conversation_member(request.user, conversation):
            raise PermissionDenied("Only members can update this channel.")
        serializer = ChannelUpdateSerializer(
            data=request.data, context={"conversation": conversation}
        )
        serializer.is_valid(raise_exception=True)
        for field in ("name", "topic", "description", "is_archived"):
            if field in serializer.validated_data:
                setattr(conversation, field, serializer.validated_data[field])
        conversation.save()
        data = conversation_payload(conversation.pk, request.user, request)
        broadcast.to_workspace(
            conversation.workspace_id,
            {"type": "conversation.updated", "conversation": data},
        )
        return Response(data)


class ConversationJoinView(APIView):
    def post(self, request, pk):
        conversation = visible_conversation_or_404(request.user, pk)
        if conversation.type != Conversation.TYPE_PUBLIC:
            raise ValidationError({"detail": "Only public channels can be joined."})
        _, created = ConversationMember.objects.get_or_create(
            conversation=conversation, user=request.user
        )
        if created:
            broadcast_member_joined(conversation, request.user, request)
        return Response(conversation_payload(conversation.pk, request.user, request))


class ConversationLeaveView(APIView):
    def post(self, request, pk):
        conversation = visible_conversation_or_404(request.user, pk)
        if conversation.type == Conversation.TYPE_DM:
            raise ValidationError({"detail": "You cannot leave a direct message."})
        deleted, _ = ConversationMember.objects.filter(
            conversation=conversation, user=request.user
        ).delete()
        if deleted:
            broadcast.to_conversation(
                conversation.pk,
                {
                    "type": "member.left",
                    "conversation_id": conversation.pk,
                    "user_id": request.user.pk,
                },
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class ConversationMembersView(APIView):
    def get(self, request, pk):
        conversation = visible_conversation_or_404(request.user, pk)
        members = (
            ConversationMember.objects.filter(conversation=conversation)
            .select_related("user")
            .order_by("joined_at")
        )
        return Response(
            MemberLiteSerializer(members, many=True, context={"request": request}).data
        )

    def post(self, request, pk):
        conversation = visible_conversation_or_404(request.user, pk)
        if conversation.type == Conversation.TYPE_DM:
            raise ValidationError(
                {"detail": "You cannot add members to a direct message."}
            )
        if not is_conversation_member(request.user, conversation):
            raise PermissionDenied("Only members can add people.")
        serializer = UserIdsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        target_ids = set(serializer.validated_data["user_ids"])
        workspace_member_ids = set(
            WorkspaceMembership.objects.filter(
                workspace_id=conversation.workspace_id, user_id__in=target_ids
            ).values_list("user_id", flat=True)
        )
        if workspace_member_ids != target_ids:
            raise ValidationError(
                {"user_ids": ["All users must be members of this workspace."]}
            )
        existing_ids = set(
            ConversationMember.objects.filter(
                conversation=conversation, user_id__in=target_ids
            ).values_list("user_id", flat=True)
        )
        for user in User.objects.filter(pk__in=target_ids - existing_ids).order_by(
            "pk"
        ):
            ConversationMember.objects.create(conversation=conversation, user=user)
            notification = Notification.objects.create(
                user=user,
                workspace_id=conversation.workspace_id,
                type=Notification.TYPE_CHANNEL_ADDED,
                actor=request.user,
                conversation=conversation,
            )
            broadcast.to_user(
                user.pk,
                {
                    "type": "notification.created",
                    "notification": NotificationSerializer(
                        notification, context={"request": request}
                    ).data,
                },
            )
            broadcast_member_joined(conversation, user, request)
        members = (
            ConversationMember.objects.filter(conversation=conversation)
            .select_related("user")
            .order_by("joined_at")
        )
        return Response(
            MemberLiteSerializer(members, many=True, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class ConversationMemberRemoveView(APIView):
    def delete(self, request, pk, user_id):
        conversation = visible_conversation_or_404(request.user, pk)
        if conversation.type == Conversation.TYPE_DM:
            raise ValidationError(
                {"detail": "You cannot remove members from a direct message."}
            )
        if request.user.pk != user_id and not is_workspace_admin(
            request.user, conversation.workspace
        ):
            raise PermissionDenied(
                "Only workspace admins can remove other members."
            )
        membership = ConversationMember.objects.filter(
            conversation=conversation, user_id=user_id
        ).first()
        if membership is None:
            raise Http404
        membership.delete()
        broadcast.to_conversation(
            conversation.pk,
            {
                "type": "member.left",
                "conversation_id": conversation.pk,
                "user_id": user_id,
            },
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class MessageListCreateView(APIView):
    def get(self, request, pk):
        conversation = visible_conversation_or_404(request.user, pk)
        limit = parse_int(
            request.query_params.get("limit", "50"), "limit", "Invalid limit."
        )
        limit = max(1, min(100, limit))
        qs = (
            message_qs()
            .filter(conversation=conversation, parent__isnull=True)
            .order_by("-created_at", "-pk")
        )
        before = request.query_params.get("before")
        if before is not None:
            before_id = parse_int(before, "before", "Invalid cursor.")
            qs = qs.filter(pk__lt=before_id)
        rows = list(qs[: limit + 1])
        has_more = len(rows) > limit
        results = MessageSerializer(
            rows[:limit], many=True, context={"request": request}
        ).data
        return Response({"results": results, "has_more": has_more})

    def post(self, request, pk):
        conversation = visible_conversation_or_404(request.user, pk)
        if conversation.is_archived:
            raise ValidationError({"detail": "This conversation is archived."})
        if not is_conversation_member(request.user, conversation):
            # Visible but not a member => public channel: posting auto-joins.
            ConversationMember.objects.create(
                conversation=conversation, user=request.user
            )
            broadcast_member_joined(conversation, request.user, request)

        content = request.data.get("content") or ""
        if not isinstance(content, str):
            raise ValidationError({"content": ["Content must be a string."]})

        parent = None
        parent_id = request.data.get("parent_id")
        if parent_id is not None:
            parent_id = parse_int(parent_id, "parent_id", "Invalid parent message.")
            parent = (
                Message.objects.filter(pk=parent_id, conversation=conversation)
                .select_related("sender")
                .first()
            )
            if parent is None:
                raise ValidationError({"parent_id": ["Invalid parent message."]})
            if parent.parent_id is not None:
                raise ValidationError(
                    {"parent_id": ["Replies can only target top-level messages."]}
                )

        attachment_ids = request.data.get("attachment_ids") or []
        if not isinstance(attachment_ids, list):
            raise ValidationError({"attachment_ids": ["Expected a list of ids."]})
        attachments = []
        if attachment_ids:
            ids = [
                parse_int(i, "attachment_ids", "Invalid attachment id.")
                for i in attachment_ids
            ]
            attachments = list(
                Attachment.objects.filter(
                    pk__in=ids, uploader=request.user, message__isnull=True
                )
            )
            if len(attachments) != len(set(ids)):
                raise ValidationError(
                    {"attachment_ids": ["One or more attachments are invalid."]}
                )

        if not content.strip() and not attachments:
            raise ValidationError(
                {"content": ["Message content or attachments are required."]}
            )

        message = Message.objects.create(
            conversation=conversation,
            sender=request.user,
            parent=parent,
            content=content,
        )
        if attachments:
            Attachment.objects.filter(pk__in=[a.pk for a in attachments]).update(
                message=message
            )
        if parent is not None:
            refresh_thread_meta(parent)
        mentions.notify_for_message(message)
        message = message_qs().get(pk=message.pk)
        data = MessageSerializer(message, context={"request": request}).data
        broadcast.to_conversation(
            conversation.pk, {"type": "message.created", "message": data}
        )
        return Response(data, status=status.HTTP_201_CREATED)


class MessageDetailView(APIView):
    def patch(self, request, pk):
        message = visible_message_or_404(request.user, pk)
        if message.sender_id != request.user.pk:
            raise PermissionDenied("Only the sender can edit a message.")
        if message.is_deleted:
            raise ValidationError({"detail": "This message has been deleted."})
        content = request.data.get("content")
        if not isinstance(content, str) or not content.strip():
            raise ValidationError({"content": ["This field is required."]})
        message.content = content
        message.edited_at = timezone.now()
        message.save(update_fields=["content", "edited_at"])
        data = MessageSerializer(message, context={"request": request}).data
        broadcast.to_conversation(
            message.conversation_id, {"type": "message.updated", "message": data}
        )
        return Response(data)

    def delete(self, request, pk):
        message = visible_message_or_404(request.user, pk)
        if message.sender_id != request.user.pk and not is_workspace_admin(
            request.user, message.conversation.workspace
        ):
            raise PermissionDenied(
                "Only the sender or a workspace admin can delete a message."
            )
        if not message.is_deleted:
            message.is_deleted = True
            message.content = ""
            message.deleted_at = timezone.now()
            message.save(update_fields=["is_deleted", "content", "deleted_at"])
            if message.parent_id:
                refresh_thread_meta(message.parent)
            broadcast.to_conversation(
                message.conversation_id,
                {
                    "type": "message.deleted",
                    "message_id": message.pk,
                    "conversation_id": message.conversation_id,
                    "parent_id": message.parent_id,
                },
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class MessageRepliesView(APIView):
    def get(self, request, pk):
        message = visible_message_or_404(request.user, pk)
        replies = message_qs().filter(parent=message).order_by("created_at", "pk")
        context = {"request": request}
        return Response(
            {
                "parent": MessageSerializer(message, context=context).data,
                "results": MessageSerializer(replies, many=True, context=context).data,
            }
        )


class MessageReactionToggleView(APIView):
    def post(self, request, pk):
        message = visible_message_or_404(request.user, pk)
        emoji = request.data.get("emoji")
        if not isinstance(emoji, str) or not emoji.strip() or len(emoji.strip()) > 32:
            raise ValidationError({"emoji": ["A valid emoji is required."]})
        emoji = emoji.strip()
        existing = Reaction.objects.filter(
            message=message, user=request.user, emoji=emoji
        )
        if existing.exists():
            existing.delete()
        else:
            Reaction.objects.create(message=message, user=request.user, emoji=emoji)
        reactions = build_reaction_groups(
            Reaction.objects.filter(message=message)
            .select_related("user")
            .order_by("created_at"),
            {"request": request},
        )
        payload = {
            "message_id": message.pk,
            "conversation_id": message.conversation_id,
            "reactions": reactions,
        }
        broadcast.to_conversation(
            message.conversation_id, {"type": "reaction.updated", **payload}
        )
        return Response(payload)


class ConversationReadView(APIView):
    def post(self, request, pk):
        conversation = visible_conversation_or_404(request.user, pk)
        now = timezone.now()
        ConversationMember.objects.filter(
            conversation=conversation, user=request.user
        ).update(last_read_at=now)
        payload = {
            "conversation_id": conversation.pk,
            "last_read_at": iso_datetime(now),
        }
        broadcast.to_user(request.user.pk, {"type": "read.updated", **payload})
        return Response(payload)


class SearchView(APIView):
    def get(self, request, workspace_id):
        workspace = workspace_or_404(request.user, workspace_id)
        q = (request.query_params.get("q") or "").strip()
        limit = parse_int(
            request.query_params.get("limit", "20"), "limit", "Invalid limit."
        )
        limit = max(1, min(50, limit))
        if not q:
            return Response({"messages": [], "channels": [], "users": []})

        visible = visible_conversations(workspace, request.user)
        context = {"request": request}

        base = message_qs().filter(conversation__in=visible, is_deleted=False)
        messages = []
        try:
            query = SearchQuery(q)
            fts = (
                base.annotate(search=SearchVector("content"))
                .filter(search=query)
                .annotate(rank=SearchRank(SearchVector("content"), query))
                .order_by("-rank", "-created_at")
            )
            messages = list(fts[:limit])
        except DatabaseError:
            messages = []
        if not messages:
            messages = list(
                base.filter(content__icontains=q).order_by("-created_at")[:limit]
            )

        channel_qs = annotate_conversations(
            visible.filter(type__in=Conversation.CHANNEL_TYPES).filter(
                Q(name__icontains=q) | Q(topic__icontains=q)
            ),
            request.user,
        ).order_by("name")[:limit]

        user_qs = (
            User.objects.filter(workspace_memberships__workspace=workspace)
            .filter(Q(username__icontains=q) | Q(display_name__icontains=q))
            .distinct()
            .order_by("username")[:limit]
        )

        return Response(
            {
                "messages": MessageWithConversationSerializer(
                    messages, many=True, context=context
                ).data,
                "channels": ConversationSerializer(
                    channel_qs, many=True, context=context
                ).data,
                "users": UserPublicSerializer(
                    user_qs, many=True, context=context
                ).data,
            }
        )


class UploadView(APIView):
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def post(self, request):
        upload = request.FILES.get("file")
        if upload is None:
            raise ValidationError({"file": ["This field is required."]})
        if upload.size > MAX_UPLOAD_SIZE:
            raise ValidationError({"file": ["File too large (max 20MB)."]})
        content_type = (
            getattr(upload, "content_type", "") or "application/octet-stream"
        )[:100]
        image_width = image_height = None
        if content_type.startswith("image/"):
            try:
                image = Image.open(upload)
                image_width, image_height = image.size
            except Exception:
                image_width = image_height = None
            finally:
                upload.seek(0)
        attachment = Attachment.objects.create(
            uploader=request.user,
            file=upload,
            original_name=(upload.name or "file")[:255],
            content_type=content_type,
            size=upload.size,
            image_width=image_width,
            image_height=image_height,
        )
        return Response(
            AttachmentSerializer(attachment, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


def pin_qs():
    return (
        Pin.objects.select_related(
            "pinned_by", "message__sender", "message__conversation"
        )
        .prefetch_related(
            Prefetch(
                "message__reactions",
                queryset=Reaction.objects.select_related("user").order_by(
                    "created_at"
                ),
            ),
            Prefetch(
                "message__attachments", queryset=Attachment.objects.order_by("id")
            ),
        )
    )


class PinListCreateView(APIView):
    def get(self, request, pk):
        conversation = visible_conversation_or_404(request.user, pk)
        pins = pin_qs().filter(conversation=conversation).order_by("-created_at")
        return Response(
            PinSerializer(pins, many=True, context={"request": request}).data
        )

    def post(self, request, pk):
        conversation = visible_conversation_or_404(request.user, pk)
        if not is_conversation_member(request.user, conversation):
            raise PermissionDenied("Only members can pin messages.")
        message_id = parse_int(
            request.data.get("message_id"), "message_id", "Invalid message."
        )
        message = Message.objects.filter(
            pk=message_id, conversation=conversation
        ).first()
        if message is None:
            raise ValidationError({"message_id": ["Invalid message."]})
        if message.is_deleted:
            raise ValidationError(
                {"message_id": ["Deleted messages cannot be pinned."]}
            )
        if Pin.objects.filter(message=message).exists():
            raise ValidationError({"message_id": ["Message is already pinned."]})
        pin = Pin.objects.create(
            conversation=conversation, message=message, pinned_by=request.user
        )
        pin = pin_qs().get(pk=pin.pk)
        return Response(
            PinSerializer(pin, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class PinDeleteView(APIView):
    def delete(self, request, pk, message_id):
        conversation = visible_conversation_or_404(request.user, pk)
        if not is_conversation_member(request.user, conversation):
            raise PermissionDenied("Only members can unpin messages.")
        pin = Pin.objects.filter(
            conversation=conversation, message_id=message_id
        ).first()
        if pin is None:
            raise Http404
        pin.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class MessageSaveToggleView(APIView):
    def post(self, request, pk):
        message = visible_message_or_404(request.user, pk)
        existing = SavedItem.objects.filter(user=request.user, message=message)
        if existing.exists():
            existing.delete()
            saved = False
        else:
            SavedItem.objects.create(user=request.user, message=message)
            saved = True
        return Response({"saved": saved})


class SavedListView(APIView):
    def get(self, request, workspace_id):
        workspace = workspace_or_404(request.user, workspace_id)
        items = (
            SavedItem.objects.filter(
                user=request.user, message__conversation__workspace=workspace
            )
            .select_related("message__sender", "message__conversation")
            .prefetch_related(
                Prefetch(
                    "message__reactions",
                    queryset=Reaction.objects.select_related("user").order_by(
                        "created_at"
                    ),
                ),
                Prefetch(
                    "message__attachments", queryset=Attachment.objects.order_by("id")
                ),
            )
            .order_by("-created_at", "-pk")
        )
        messages = [item.message for item in items]
        return Response(
            MessageWithConversationSerializer(
                messages, many=True, context={"request": request}
            ).data
        )
