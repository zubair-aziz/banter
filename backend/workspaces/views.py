from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import (
    ROLE_ADMIN,
    ROLE_MEMBER,
    ROLE_OWNER,
    Invitation,
    Workspace,
    WorkspaceMembership,
)
from .permissions import IsWorkspaceAdmin, IsWorkspaceMember, get_membership
from .serializers import (
    InvitationCreateSerializer,
    InvitationSerializer,
    MemberSerializer,
    WorkspaceCreateSerializer,
    WorkspaceSerializer,
    WorkspaceUpdateSerializer,
)
from .tasks import send_invitation_email


class WorkspaceListCreateView(APIView):
    def get(self, request):
        workspaces = (
            Workspace.objects.filter(memberships__user=request.user)
            .order_by("created_at")
            .distinct()
        )
        serializer = WorkspaceSerializer(
            workspaces, many=True, context={"request": request}
        )
        return Response(serializer.data)

    def post(self, request):
        serializer = WorkspaceCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        workspace = Workspace.objects.create(
            name=serializer.validated_data["name"], owner=request.user
        )
        WorkspaceMembership.objects.create(
            workspace=workspace, user=request.user, role=ROLE_OWNER
        )
        return Response(
            WorkspaceSerializer(workspace, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class WorkspaceDetailView(APIView):
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_object(self, request, workspace_id):
        return get_object_or_404(
            Workspace.objects.filter(memberships__user=request.user),
            pk=workspace_id,
        )

    def get(self, request, workspace_id):
        workspace = self.get_object(request, workspace_id)
        return Response(
            WorkspaceSerializer(workspace, context={"request": request}).data
        )

    def patch(self, request, workspace_id):
        workspace = self.get_object(request, workspace_id)
        membership = get_membership(request.user, workspace.id)
        if membership.role not in (ROLE_OWNER, ROLE_ADMIN):
            return Response(
                {"detail": "You must be a workspace admin."},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = WorkspaceUpdateSerializer(
            workspace, data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(
            WorkspaceSerializer(workspace, context={"request": request}).data
        )

    def delete(self, request, workspace_id):
        workspace = self.get_object(request, workspace_id)
        if workspace.owner_id != request.user.id:
            return Response(
                {"detail": "Only the workspace owner can delete it."},
                status=status.HTTP_403_FORBIDDEN,
            )
        workspace.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class WorkspaceMemberListView(APIView):
    permission_classes = [IsAuthenticated, IsWorkspaceMember]

    def get(self, request, workspace_id):
        memberships = (
            WorkspaceMembership.objects.filter(workspace_id=workspace_id)
            .select_related("user")
            .order_by("user__username")
        )
        serializer = MemberSerializer(
            memberships, many=True, context={"request": request}
        )
        return Response(serializer.data)


class WorkspaceMemberDetailView(APIView):
    permission_classes = [IsAuthenticated, IsWorkspaceAdmin]

    def get_target(self, workspace_id, user_id):
        return get_object_or_404(
            WorkspaceMembership.objects.select_related("user"),
            workspace_id=workspace_id,
            user_id=user_id,
        )

    def patch(self, request, workspace_id, user_id):
        target = self.get_target(workspace_id, user_id)
        role = request.data.get("role")
        if role not in (ROLE_ADMIN, ROLE_MEMBER):
            return Response(
                {"role": ['Role must be "admin" or "member".']},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if target.role == ROLE_OWNER:
            return Response(
                {"detail": "The owner's role cannot be changed."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        target.role = role
        target.save(update_fields=["role"])
        return Response(MemberSerializer(target, context={"request": request}).data)

    def delete(self, request, workspace_id, user_id):
        target = self.get_target(workspace_id, user_id)
        if target.role == ROLE_OWNER:
            return Response(
                {"detail": "The workspace owner cannot be removed."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        # Imported lazily so the workspaces app does not depend on chat at
        # module load time.
        from chat.models import ConversationMember

        ConversationMember.objects.filter(
            conversation__workspace_id=workspace_id, user_id=user_id
        ).delete()
        target.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class InvitationListCreateView(APIView):
    permission_classes = [IsAuthenticated, IsWorkspaceAdmin]

    def get(self, request, workspace_id):
        invitations = Invitation.objects.filter(
            workspace_id=workspace_id,
            accepted_at__isnull=True,
            expires_at__gt=timezone.now(),
        ).order_by("-created_at")
        serializer = InvitationSerializer(
            invitations, many=True, context={"request": request}
        )
        return Response(serializer.data)

    def post(self, request, workspace_id):
        workspace = get_object_or_404(Workspace, pk=workspace_id)
        serializer = InvitationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        invitation = Invitation.objects.create(
            workspace=workspace,
            email=serializer.validated_data["email"],
            role=serializer.validated_data["role"],
            invited_by=request.user,
        )
        send_invitation_email.delay(invitation.id)
        return Response(
            InvitationSerializer(invitation, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class InvitationAcceptView(APIView):
    def post(self, request):
        token = request.data.get("token")
        if not token:
            return Response(
                {"token": ["This field is required."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            invitation = (
                Invitation.objects.select_related("workspace")
                .filter(token=token)
                .first()
            )
        except (DjangoValidationError, ValueError):
            invitation = None
        if invitation is None:
            return Response(
                {"detail": "Invitation not found."}, status=status.HTTP_404_NOT_FOUND
            )

        workspace = invitation.workspace
        membership = WorkspaceMembership.objects.filter(
            workspace=workspace, user=request.user
        ).first()

        if membership is None:
            if invitation.is_expired:
                return Response(
                    {"detail": "This invitation has expired."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            role = (
                invitation.role
                if invitation.role in (ROLE_ADMIN, ROLE_MEMBER)
                else ROLE_MEMBER
            )
            membership = WorkspaceMembership.objects.create(
                workspace=workspace, user=request.user, role=role
            )
            self._join_general(workspace, request.user)
            if invitation.accepted_at is None:
                invitation.accepted_at = timezone.now()
                invitation.save(update_fields=["accepted_at"])
            member_data = MemberSerializer(
                membership, context={"request": request}
            ).data
            # Imported lazily so the workspaces app does not depend on chat at
            # module load time.
            from chat.broadcast import to_workspace

            to_workspace(
                workspace.id,
                {"type": "workspace.member.joined", "member": member_data},
            )

        return Response(
            {
                "workspace": WorkspaceSerializer(
                    workspace, context={"request": request}
                ).data
            }
        )

    @staticmethod
    def _join_general(workspace, user):
        from chat.models import Conversation, ConversationMember

        general = Conversation.objects.filter(
            workspace=workspace, type="public", name="general"
        ).first()
        if general is not None:
            ConversationMember.objects.get_or_create(conversation=general, user=user)
