"""JWT authentication middleware for WebSocket connections.

Validates the ``?token=<jwt access>`` query parameter with SimpleJWT and sets
``scope["user"]`` to the matching active user, or ``AnonymousUser`` on any
failure (missing, malformed, expired, or unknown-user token).
"""

from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import AccessToken


@database_sync_to_async
def _user_from_token(raw_token):
    User = get_user_model()
    try:
        token = AccessToken(raw_token)
        return User.objects.get(pk=token["user_id"], is_active=True)
    except (TokenError, KeyError, User.DoesNotExist):
        return AnonymousUser()


class JWTAuthMiddleware:
    """ASGI middleware that authenticates WebSocket scopes via SimpleJWT."""

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        scope = dict(scope)
        query = parse_qs(scope.get("query_string", b"").decode())
        raw_token = (query.get("token") or [""])[0]
        scope["user"] = (
            await _user_from_token(raw_token) if raw_token else AnonymousUser()
        )
        return await self.inner(scope, receive, send)
