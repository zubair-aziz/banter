import pytest
from rest_framework.test import APIClient


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def user(db, django_user_model):
    return django_user_model.objects.create_user(
        username="alice",
        email="alice@example.com",
        password="pass12345",
        display_name="Alice",
    )


@pytest.fixture
def other_user(db, django_user_model):
    return django_user_model.objects.create_user(
        username="bob",
        email="bob@example.com",
        password="pass12345",
        display_name="Bob",
    )


@pytest.fixture
def auth_client(api_client, user):
    api_client.force_authenticate(user=user)
    return api_client


@pytest.fixture
def workspace(db, user):
    from workspaces.models import Workspace, WorkspaceMembership

    ws = Workspace.objects.create(name="Acme", slug="acme", owner=user)
    WorkspaceMembership.objects.create(workspace=ws, user=user, role="owner")
    return ws


@pytest.fixture
def membership(workspace, other_user):
    from workspaces.models import WorkspaceMembership

    return WorkspaceMembership.objects.create(
        workspace=workspace, user=other_user, role="member"
    )
