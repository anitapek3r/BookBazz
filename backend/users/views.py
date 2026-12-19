from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models import Count, Q
from django.utils.translation import gettext as _
from rest_framework import generics, permissions, status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from config.throttling import AddressThrottle, PerUserThrottle
from safety.services import blocked_by

from . import mail, places
from .serializers import (
    EmailTokenObtainPairSerializer,
    PickupCitySerializer,
    PublicProfileSerializer,
    RegisterSerializer,
    SessionRefreshSerializer,
    UserSerializer,
)
from .sessions import RefreshCookieMixin, refresh_token_of
from .tokens import login_tokens


class RegisterThrottle(AddressThrottle):
    scope = "register"
    rate = "10/hour"


class RegisterView(RefreshCookieMixin, generics.CreateAPIView):
    """POST /api/auth/register/ — create an account, email a link to confirm the address, and log the user in."""

    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]
    throttle_classes = [RegisterThrottle]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        if settings.REQUIRE_CONFIRMED_EMAIL:
            mail.send_confirm_email(user)
        return Response({"user": UserSerializer(user).data, **login_tokens(user)}, status=status.HTTP_201_CREATED)


class LoginView(RefreshCookieMixin, TokenObtainPairView):
    """POST /api/auth/login/ — {email, password} -> {access, refresh, user}."""

    serializer_class = EmailTokenObtainPairSerializer
    permission_classes = [permissions.AllowAny]


class RefreshView(RefreshCookieMixin, TokenRefreshView):
    """POST /api/auth/refresh/ — {refresh} (or the cookie) -> {access, refresh}. The old one stops working."""

    serializer_class = SessionRefreshSerializer

    def get_serializer(self, *args, **kwargs):
        kwargs["data"] = {"refresh": refresh_token_of(self.request)}
        return super().get_serializer(*args, **kwargs)


class DemoLoginThrottle(AddressThrottle):
    scope = "demo-login"
    rate = "20/min"


class DemoLoginView(RefreshCookieMixin, generics.GenericAPIView):
    """
    GET  /api/auth/demo/ -> {"available": bool}: is there a demo account to try? (The login page asks on load, which
                            also wakes the free server up.)
    POST /api/auth/demo/ -> {access, refresh, user} for the demo account (settings.DEMO_LOGIN_EMAIL), like login.
    The password never has to be in the website's code. Only on the demo site (DEMO_MODE); DEMO_LOGIN_EMAIL=""
    also turns it off.
    """

    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def get_throttles(self):
        # only logging in is limited; the availability check runs on every visit to the login page
        return [DemoLoginThrottle()] if self.request.method == "POST" else []

    def demo_user(self):
        email = settings.DEMO_LOGIN_EMAIL
        if not settings.DEMO_MODE or not email:
            return None
        return get_user_model().objects.filter(email=email, is_active=True).first()

    def get(self, request):
        return Response({"available": self.demo_user() is not None})

    def post(self, request):
        user = self.demo_user()
        if user is None:
            return Response({"detail": _("The demo account isn't available.")}, status=status.HTTP_404_NOT_FOUND)
        return Response({"user": UserSerializer(user).data, **login_tokens(user)})


class MeView(generics.RetrieveUpdateAPIView):
    """GET/PATCH /api/auth/me/ — the logged-in user's account."""

    serializer_class = UserSerializer

    def get_object(self):
        return self.request.user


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


class PlaceSearchThrottle(PerUserThrottle):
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
