from django.contrib.auth import get_user_model
from django.db.models import Count, Q
from django.utils.translation import gettext as _
from rest_framework import generics, permissions, status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView

from . import places
from .serializers import (
    EmailTokenObtainPairSerializer,
    PickupCitySerializer,
    PublicProfileSerializer,
    RegisterSerializer,
    UserSerializer,
)


class RegisterView(generics.CreateAPIView):
    """POST /api/auth/register/ — create an account and log the user in right away."""

    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]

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


class PlaceSearchThrottle(UserRateThrottle):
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
