"""
WebSocket authentication with the same JWT access token the REST API uses.
Browsers can't set headers on WebSocket connections, so the token goes in the URL:
    ws://127.0.0.1:8000/ws/chat/?token=<access token>
"""

from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.middleware import BaseMiddleware
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import AccessToken

from users.tokens import session_is_current


@database_sync_to_async
def user_from_token(raw_token):
    try:
        token = AccessToken(raw_token)
        user = get_user_model().objects.get(pk=token["user_id"], is_active=True)
        return user if session_is_current(token, user) else AnonymousUser()
    except (TokenError, KeyError, get_user_model().DoesNotExist):
        return AnonymousUser()


class JWTAuthMiddleware(BaseMiddleware):
    async def __call__(self, scope, receive, send):
        query = parse_qs(scope.get("query_string", b"").decode())
        token = (query.get("token") or [None])[0]
        scope["user"] = await user_from_token(token) if token else AnonymousUser()
        return await super().__call__(scope, receive, send)
