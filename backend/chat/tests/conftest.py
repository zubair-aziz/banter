import pytest
from rest_framework.test import APIClient


@pytest.fixture
def bob_client(other_user):
    client = APIClient()
    client.force_authenticate(user=other_user)
    return client


@pytest.fixture
def general(workspace):
    from chat.models import Conversation

    return Conversation.objects.get(workspace=workspace, name="general")
