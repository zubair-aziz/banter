from django.urls import path

from . import views

urlpatterns = [
    path("workspaces/", views.WorkspaceListCreateView.as_view(), name="workspace-list"),
    path(
        "workspaces/<int:workspace_id>/",
        views.WorkspaceDetailView.as_view(),
        name="workspace-detail",
    ),
    path(
        "workspaces/<int:workspace_id>/members/",
        views.WorkspaceMemberListView.as_view(),
        name="workspace-members",
    ),
    path(
        "workspaces/<int:workspace_id>/members/<int:user_id>/",
        views.WorkspaceMemberDetailView.as_view(),
        name="workspace-member-detail",
    ),
    path(
        "workspaces/<int:workspace_id>/invitations/",
        views.InvitationListCreateView.as_view(),
        name="workspace-invitations",
    ),
    path(
        "invitations/accept/",
        views.InvitationAcceptView.as_view(),
        name="invitation-accept",
    ),
]
