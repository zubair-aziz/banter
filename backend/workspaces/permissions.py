from rest_framework.permissions import BasePermission

from .models import Workspace, WorkspaceMembership


def get_membership(user, workspace_id):
    """Return the WorkspaceMembership for user in workspace_id, or None."""
    if user is None or not user.is_authenticated or workspace_id is None:
        return None
    return WorkspaceMembership.objects.filter(
        workspace_id=workspace_id, user=user
    ).first()


def _workspace_id_from_view(view):
    for key in ("workspace_id", "workspace_pk"):
        value = view.kwargs.get(key)
        if value is not None:
            return value
    return None


def _workspace_id_from_object(obj):
    if isinstance(obj, Workspace):
        return obj.pk
    workspace_id = getattr(obj, "workspace_id", None)
    if workspace_id is not None:
        return workspace_id
    conversation = getattr(obj, "conversation", None)
    if conversation is not None:
        return conversation.workspace_id
    message = getattr(obj, "message", None)
    if message is not None:
        return message.conversation.workspace_id
    return None


class IsWorkspaceMember(BasePermission):
    """Allows access only to members of the workspace in scope.

    The workspace is resolved from the view kwargs (`workspace_id` /
    `workspace_pk`) for `has_permission`, and from the object itself
    (a Workspace, or anything carrying `workspace`, `conversation` or
    `message`) for `has_object_permission`. When no workspace can be
    resolved the check passes, deferring to queryset scoping.
    """

    message = "You must be a member of this workspace."
    allowed_roles = ("owner", "admin", "member")

    def has_permission(self, request, view):
        workspace_id = _workspace_id_from_view(view)
        if workspace_id is None:
            return True
        return self._check(request.user, workspace_id)

    def has_object_permission(self, request, view, obj):
        workspace_id = _workspace_id_from_object(obj)
        if workspace_id is None:
            return True
        return self._check(request.user, workspace_id)

    def _check(self, user, workspace_id):
        membership = get_membership(user, workspace_id)
        return membership is not None and membership.role in self.allowed_roles


class IsWorkspaceAdmin(IsWorkspaceMember):
    """Allows access only to workspace admins (or the owner)."""

    message = "You must be a workspace admin."
    allowed_roles = ("owner", "admin")
