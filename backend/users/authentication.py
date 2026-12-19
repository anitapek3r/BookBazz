from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import AuthenticationFailed

from .tokens import session_is_current


class SessionJWTAuthentication(JWTAuthentication):
    """JWT login that also refuses tokens from sessions that were ended (password change, log out everywhere)."""

    def get_user(self, validated_token):
        user = super().get_user(validated_token)
        if not session_is_current(validated_token, user):
            raise AuthenticationFailed("This session has ended. Log in again.", code="session_ended")
        return user
