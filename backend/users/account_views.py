"""/api/auth/...: sessions, email confirmation, passwords, deleting an account (rules in users/accounts.py)."""

from contextlib import suppress

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError
from django.utils.translation import gettext as _
from rest_framework import permissions, serializers, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError

from config.throttling import AddressThrottle, PerUserThrottle, short_hash

from . import accounts, login_guard, mail, tokens
from .serializers import AcceptTermsSerializer, UserSerializer, available_email
from .sessions import RefreshCookieMixin, drop_cookie, refresh_token_of


class EmailLinkThrottle(AddressThrottle):
    scope = "email-link"
    rate = "20/hour"


class ForgotPerEmailThrottle(AddressThrottle):
    """Per address written in the form, whether or not it has an account: nobody's inbox gets flooded."""

    scope = "forgot-email"
    rate = "3/hour"

    def get_cache_key(self, request, view):
        ident = short_hash(str(request.data.get("email", "")).strip().lower())
        return self.cache_format % {"scope": self.scope, "ident": ident}


class SendEmailThrottle(PerUserThrottle):
    scope = "send-email"
    rate = "5/hour"


class ExportThrottle(PerUserThrottle):
    scope = "export"
    rate = "5/hour"


class AcceptTermsView(APIView):
    """POST /api/auth/terms/ {accept_terms: true}: accounts from before the terms, or after they changed."""

    def post(self, request):
        AcceptTermsSerializer(data=request.data).is_valid(raise_exception=True)
        if request.user.needs_terms:
            accounts.accept_terms(request.user)
        return Response(UserSerializer(request.user).data)


def need_email_service():
    if not settings.EMAIL_AVAILABLE:
        raise PermissionDenied(_("This site can't send emails yet."))


def check_password(request, password) -> None:
    """Ask for the password again before a serious change (limited like the login, so it can't be guessed)."""
    if request.user.is_demo:
        raise PermissionDenied(_("The demo account is shared, so this can't be changed here."))
    login_guard.count_try(request, request.user.email)
    if not request.user.check_password(str(password or "")):
        raise ValidationError({"detail": _("That isn't your current password.")})
    login_guard.forget_tries(request, request.user.email)


def check_email_field(request) -> str:
    try:
        return serializers.EmailField(max_length=254).run_validation(request.data.get("email", "")).lower()
    except serializers.ValidationError as e:
        raise ValidationError({"email": e.detail}) from e


def check_new_password(password, user) -> str:
    password = str(password or "")
    try:
        validate_password(password, user=user)
    except DjangoValidationError as e:
        raise ValidationError({"detail": " ".join(e.messages)}) from e
    return password


class PublicView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []


class LogoutView(PublicView):
    """POST /api/auth/logout/ {refresh} (or the cookie) — this device's refresh token stops working."""

    def post(self, request):
        with suppress(TokenError):  # already expired or used: logged out either way
            tokens.SessionRefreshToken(refresh_token_of(request)).blacklist()
        response = Response(status=status.HTTP_204_NO_CONTENT)
        drop_cookie(response)
        return response


class LogoutEverywhereView(APIView):
    """POST /api/auth/logout-all/ — log out on every device, this one too."""

    def post(self, request):
        if request.user.is_demo:
            raise PermissionDenied(_("The demo account is shared, so this can't be changed here."))
        accounts.end_sessions(request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ConfirmEmailView(PublicView):
    """POST /api/auth/email/confirm/ {token} — the link of the sign-up email, or "change.<token>" for a new address."""

    throttle_classes = [EmailLinkThrottle]

    def post(self, request):
        raw = str(request.data.get("token", ""))
        changing = raw.startswith("change.")
        purpose = tokens.CHANGE_EMAIL if changing else tokens.CONFIRM_EMAIL
        found = tokens.read_link_token(purpose, raw.removeprefix("change."))
        if found is None:
            raise ValidationError({"detail": _("This link doesn't work any more. Ask for a new one.")})
        user, data = found
        if changing:
            try:
                accounts.change_email(user, available_email(data["email"]))
            except (IntegrityError, serializers.ValidationError):  # taken since the link was sent
                raise ValidationError({"detail": _("An account with this email already exists.")}) from None
        else:
            accounts.confirm_email(user)
        return Response({"changed": changing})


class ResendConfirmationView(APIView):
    """POST /api/auth/email/resend/ — send the confirmation link again."""

    throttle_classes = [SendEmailThrottle]

    def post(self, request):
        need_email_service()
        if request.user.email_confirmed_at is None:
            mail.send_confirm_email(request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ChangeEmailView(APIView):
    """POST /api/auth/email/change/ {email, password} — sends a link to the new address; it counts once opened."""

    throttle_classes = [SendEmailThrottle]

    def post(self, request):
        need_email_service()
        check_password(request, request.data.get("password"))
        email = check_email_field(request)
        try:
            available_email(email)
        except serializers.ValidationError as e:
            raise ValidationError({"email": e.detail}) from e
        mail.send_change_email(request.user, email)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ForgotPasswordView(PublicView):
    """POST /api/auth/password/forgot/ {email} — always the same answer, whether or not the account exists."""

    throttle_classes = [EmailLinkThrottle, ForgotPerEmailThrottle]

    def post(self, request):
        need_email_service()
        email = check_email_field(request)
        user = get_user_model().objects.filter(email=email, is_active=True).first()
        if user and not user.is_demo:
            mail.send_reset_password(user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ResetPasswordView(PublicView):
    """POST /api/auth/password/reset/ {token, password} — ends every session; the link works once."""

    throttle_classes = [EmailLinkThrottle]

    def post(self, request):
        found = tokens.read_link_token(tokens.RESET_PASSWORD, request.data.get("token", ""))
        if found is None:
            raise ValidationError({"detail": _("This link doesn't work any more. Ask for a new one.")})
        user, _data = found
        password = check_new_password(request.data.get("password"), user)
        accounts.set_password(user, password)
        accounts.confirm_email(user)  # the link was opened from this inbox
        login_guard.forget_tries(request, user.email)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ChangePasswordView(RefreshCookieMixin, APIView):
    """POST /api/auth/password/change/ {current_password, password} -> new tokens; other devices are logged out."""

    def post(self, request):
        check_password(request, request.data.get("current_password"))
        password = check_new_password(request.data.get("password"), request.user)
        accounts.set_password(request.user, password)
        return Response({"user": UserSerializer(request.user).data, **tokens.login_tokens(request.user)})


class DeleteAccountView(APIView):
    """POST /api/auth/account/delete/ {password}"""

    def post(self, request):
        check_password(request, request.data.get("password"))
        if request.user.is_staff:
            raise PermissionDenied(_("Staff accounts are deleted in the admin."))
        accounts.delete_account(request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ExportView(APIView):
    """GET /api/auth/account/export/ — my data as JSON."""

    throttle_classes = [ExportThrottle]

    def get(self, request):
        return Response(accounts.export_data(request.user))
