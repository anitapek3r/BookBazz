import hashlib
from collections.abc import Mapping

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models import Count, Q
from django.utils.translation import gettext as _
from rest_framework import generics, permissions, status
from rest_framework.exceptions import PermissionDenied, Throttled, ValidationError
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView

from config.visitors import ReaderThrottle, VisitorThrottle
from safety.services import blocked_by

from . import accounts, contact, passwords, pictures, places
from .serializers import (
    ChangePasswordSerializer,
    ContactSerializer,
    CurrentPasswordSerializer,
    EmailTokenObtainPairSerializer,
    ForgotPasswordSerializer,
    PickupCitySerializer,
    PictureSerializer,
    PublicProfileSerializer,
    RegisterSerializer,
    ResetPasswordSerializer,
    UserSerializer,
)


class RegisterThrottle(VisitorThrottle):
    scope = "register"
    rate = "20/hour"


class RegisterView(generics.CreateAPIView):
    """POST /api/auth/register/ — create an account and log the user in right away."""

    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]
    throttle_classes = [RegisterThrottle]

    def throttled(self, request, wait):
        raise Throttled(detail=_("Too many new accounts were made from here. Try again in an hour."))

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        refresh = RefreshToken.for_user(user)
        return Response(
            {"user": UserSerializer(user).data, "access": str(refresh.access_token), "refresh": str(refresh)},
            status=status.HTTP_201_CREATED,
        )


class LoginView(TokenObtainPairView):
    """POST /api/auth/login/ — {email, password} -> {access, refresh, user}."""

    serializer_class = EmailTokenObtainPairSerializer
    permission_classes = [permissions.AllowAny]


class DemoLoginThrottle(VisitorThrottle):
    scope = "demo-login"
    rate = "20/min"


class DemoLoginView(generics.GenericAPIView):
    """
    GET  /api/auth/demo/ -> {"available": bool}: is there a demo account to try? (The login page asks on load, which
                            also wakes the free server up.)
    POST /api/auth/demo/ -> {access, refresh, user} for the demo account (settings.DEMO_LOGIN_EMAIL), like login.
    The password never has to be in the website's code; DEMO_LOGIN_EMAIL="" turns this off.
    """

    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def get_throttles(self):
        # only logging in is limited; the availability check runs on every visit to the login page
        return [DemoLoginThrottle()] if self.request.method == "POST" else []

    def demo_user(self):
        email = settings.DEMO_LOGIN_EMAIL
        return get_user_model().objects.filter(email=email, is_active=True).first() if email else None

    def get(self, request):
        return Response({"available": self.demo_user() is not None})

    def post(self, request):
        user = self.demo_user()
        if user is None:
            return Response({"detail": _("The demo account isn't available.")}, status=status.HTTP_404_NOT_FOUND)
        refresh = RefreshToken.for_user(user)
        return Response(
            {"user": UserSerializer(user).data, "access": str(refresh.access_token), "refresh": str(refresh)}
        )


class PasswordLinkThrottle(VisitorThrottle):
    scope = "password-link"
    rate = "20/hour"


class ForgotPerEmailThrottle(VisitorThrottle):
    """Per address written in the form, with or without an account: nobody's inbox gets flooded."""

    scope = "forgot-email"
    rate = "3/hour"

    def get_cache_key(self, request, view):
        email = str(request.data.get("email", "") if isinstance(request.data, Mapping) else "").strip().lower()
        return self.cache_format % {"scope": self.scope, "ident": hashlib.sha256(email.encode()).hexdigest()}


class ForgotPasswordView(generics.GenericAPIView):
    """POST /api/auth/password/forgot/ {email} -> 204, the same answer whether or not the account exists."""

    serializer_class = ForgotPasswordSerializer
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = [PasswordLinkThrottle, ForgotPerEmailThrottle]

    def post(self, request):
        if not settings.EMAIL_AVAILABLE:
            return Response(
                {"detail": _("The site can't send emails right now. Try again later.")},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        passwords.send_link(serializer.validated_data["email"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class ResetPasswordView(generics.GenericAPIView):
    """POST /api/auth/password/reset/ {key, password} -> 204. The link works once; every device is logged out."""

    serializer_class = ResetPasswordSerializer
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = [PasswordLinkThrottle]

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        accounts.change_password(user, serializer.validated_data["password"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class ContactThrottle(ReaderThrottle):
    scope = "contact"
    rate = "5/hour"


class AllContactThrottle(UserRateThrottle):
    """Everyone together: the email service has a daily limit, and forgotten passwords need it too."""

    scope = "contact-all"
    rate = "50/day"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": "everyone"}


class ContactView(generics.GenericAPIView):
    """POST /api/contact/ {title, message, email} -> 204: emailed to the owner of the site, whose address stays secret."""

    serializer_class = ContactSerializer
    throttle_classes = [ContactThrottle, AllContactThrottle]

    def throttled(self, request, wait):
        raise Throttled(detail=_("Too many messages were sent. Try again later."))

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        letter = serializer.validated_data
        if not contact.available() or not contact.send(
            request.user, letter["title"], letter["message"], letter["email"]
        ):
            return Response(
                {"detail": _("The site can't send emails right now. Try again later.")},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(generics.RetrieveUpdateAPIView):
    """GET/PATCH /api/auth/me/ — the logged-in user's account."""

    serializer_class = UserSerializer

    def get_object(self):
        return self.request.user


class CurrentPasswordThrottle(UserRateThrottle):
    """Someone at a computer left logged in shouldn't be able to guess the password."""

    scope = "current-password"
    rate = "10/hour"


class ChangePasswordView(generics.GenericAPIView):
    """POST /api/auth/password/change/ {current_password, password} -> new tokens; other devices are logged out."""

    serializer_class = ChangePasswordSerializer
    throttle_classes = [CurrentPasswordThrottle]

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        accounts.change_password(request.user, serializer.validated_data["password"])
        refresh = RefreshToken.for_user(request.user)
        return Response({"access": str(refresh.access_token), "refresh": str(refresh)})


class DeleteAccountView(generics.GenericAPIView):
    """POST /api/auth/me/delete/ {current_password} -> 204. The account and everything it wrote are gone for good."""

    serializer_class = CurrentPasswordSerializer
    throttle_classes = [CurrentPasswordThrottle]

    def post(self, request):
        self.get_serializer(data=request.data).is_valid(raise_exception=True)
        if request.user.is_staff:  # the last moderator could lock everyone out of the admin
            raise PermissionDenied(_("Staff accounts are deleted in the admin."))
        accounts.delete_account(request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class PictureThrottle(ReaderThrottle):
    scope = "picture"
    rate = "30/hour"


class PictureView(generics.GenericAPIView):
    """PUT /api/auth/me/picture/ {image} (multipart) and DELETE -> the user. The photo is cut to a small square."""

    serializer_class = PictureSerializer
    throttle_classes = [PictureThrottle]

    def put(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            pictures.set_picture(request.user, serializer.validated_data["image"])
        except ValueError:
            raise ValidationError(
                {"detail": _("This file isn't a photo we can use. Try a JPG, PNG or WebP photo.")}
            ) from None
        return Response(UserSerializer(request.user).data)

    def delete(self, request):
        pictures.remove_picture(request.user)
        return Response(UserSerializer(request.user).data)


class PublicProfileView(generics.RetrieveAPIView):
    """GET /api/users/<id>/ — someone's public profile (open it by clicking their name)."""

    serializer_class = PublicProfileSerializer

    def get_queryset(self):
        active = Q(listings__status="ACTIVE")
        return (
            get_user_model()
            .objects.filter(is_active=True)
            .exclude(pk__in=blocked_by(self.request.user))  # someone who blocked me: not found
            .annotate(
                selling_count=Count("listings", filter=active & Q(listings__library="SELL")),
                wishlist_count=Count("listings", filter=active & Q(listings__library="BUY")),
            )
            .prefetch_related("pickup_cities")
        )


class PickupCityListView(generics.ListCreateAPIView):
    """
    GET  /api/profile/cities/   my pickup cities
    POST /api/profile/cities/   {name, full_name, latitude, longitude}  (a result of /api/places/search/; max 5)
    """

    serializer_class = PickupCitySerializer
    pagination_class = None

    def get_queryset(self):
        return self.request.user.pickup_cities.all()

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class PickupCityDeleteView(generics.DestroyAPIView):
    """DELETE /api/profile/cities/<id>/"""

    serializer_class = PickupCitySerializer

    def get_queryset(self):
        return self.request.user.pickup_cities.all()


class PlaceSearchThrottle(ReaderThrottle):
    scope = "places"
    rate = "20/min"  # protects OpenStreetMap's free service from one user hammering it


class PlaceSearchView(generics.GenericAPIView):
    """GET /api/places/search/?q=haifa — cities from OpenStreetMap (Nominatim). 503 if it's unavailable."""

    throttle_classes = [PlaceSearchThrottle]

    def get(self, request):
        query = request.query_params.get("q", "")
        if len(query.strip()) < 2:
            raise ValidationError({"q": _("Type at least 2 letters.")})
        try:
            return Response({"results": places.search_cities(query)})
        except places.PlacesUnavailable as e:
            return Response({"detail": str(e)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
