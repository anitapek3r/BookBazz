from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from django.utils import timezone
from django.utils.translation import get_language
from django.utils.translation import gettext as _
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer, TokenRefreshSerializer

from safety.models import Block

from . import login_guard
from .models import MAX_PICKUP_CITIES, PickupCity
from .tokens import SessionRefreshToken, session_is_current

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    email_confirmed = serializers.SerializerMethodField()
    needs_email_confirmation = serializers.BooleanField(read_only=True)
    needs_terms = serializers.BooleanField(read_only=True)
    is_demo = serializers.BooleanField(read_only=True)

    class Meta:
        model = User
        fields = (
            "id",
            "email",
            "display_name",
            "gender",
            "date_joined",
            "email_confirmed",
            "needs_email_confirmation",
            "needs_terms",
            "is_demo",
        )
        read_only_fields = ("id", "email", "date_joined")
        # once chosen, gender can be changed but not cleared
        extra_kwargs = {"gender": {"allow_blank": False}}

    def get_email_confirmed(self, obj) -> bool:
        return obj.email_confirmed_at is not None

    def validate_display_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError(_("Display name cannot be empty."))
        return value


def available_email(value):
    """A new address for an account: lowercase, not reserved, not used by someone else."""
    value = value.strip().lower()
    if value.endswith("@" + settings.DEMO_EMAIL_DOMAIN):  # reserved for the demo readers (config/settings.py)
        raise serializers.ValidationError(_("This email address can't be used. Please use your own email."))
    if User.objects.filter(email__iexact=value).exists():
        raise serializers.ValidationError(_("An account with this email already exists."))
    return value


class AcceptTermsSerializer(serializers.Serializer):
    """The box "I'm 18 or older, and I accept the terms of use and the privacy policy"."""

    accept_terms = serializers.BooleanField(write_only=True)

    def validate_accept_terms(self, value):
        if not value:
            raise serializers.ValidationError(
                _("To use BookBazz you need to be 18 or older and accept the terms of use and the privacy policy.")
            )
        return value


class RegisterSerializer(AcceptTermsSerializer, serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, style={"input_type": "password"})

    class Meta:
        model = User
        fields = ("id", "email", "display_name", "gender", "password", "accept_terms")
        read_only_fields = ("id",)
        # validate_email checks uniqueness (case-insensitive) with a clear, translated message, instead of the
        # model's generic "User with this email address already exists."
        extra_kwargs = {"email": {"validators": []}, "gender": {"required": True, "allow_blank": False}}

    def validate_email(self, value):
        return available_email(value)

    def validate_display_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError(_("Display name cannot be empty."))
        return value

    def validate(self, attrs):
        # Run Django's password validators (length, common passwords, similarity to email...).
        validate_password(
            attrs["password"], user=User(email=attrs.get("email"), display_name=attrs.get("display_name"))
        )
        return attrs

    def create(self, validated_data):
        validated_data.pop("accept_terms")
        return User.objects.create_user(
            language=get_language() or "en",
            terms_version=settings.TERMS_VERSION,
            terms_accepted_at=timezone.now(),
            **validated_data,
        )


class EmailTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Login with email (case-insensitive) + password; also returns the user. Guessing is stopped (login_guard)."""

    token_class = SessionRefreshToken

    def validate(self, attrs):
        email = attrs[self.username_field] = attrs.get(self.username_field, "").strip().lower()
        request = self.context["request"]
        login_guard.count_try(request, email)
        try:
            data = super().validate(attrs)
        except AuthenticationFailed:
            user = User.objects.filter(email=email, is_active=False).first()
            if user and user.check_password(attrs["password"]):  # only its owner learns this
                raise PermissionDenied(_("This account is suspended.")) from None
            raise
        login_guard.forget_tries(request, email)
        language = get_language() or "en"
        if self.user.language != language:
            self.user.language = language
            self.user.save(update_fields=["language"])
        data["user"] = UserSerializer(self.user).data
        return data


class SessionRefreshSerializer(TokenRefreshSerializer):
    """A new pair of tokens for a refresh token that works once, unless its session was ended."""

    token_class = SessionRefreshToken

    @transaction.atomic
    def validate(self, attrs):
        token = self.token_class(attrs["refresh"])
        # the lock: two requests at the same moment can't both use the same token
        user = User.objects.select_for_update().filter(pk=token.get("user_id")).first()
        if user is None or not session_is_current(token, user):
            raise AuthenticationFailed("This session has ended. Log in again.", "session_ended")
        return super().validate(attrs)


class PickupCitySerializer(serializers.ModelSerializer):
    class Meta:
        model = PickupCity
        fields = ("id", "name", "full_name", "latitude", "longitude")

    def validate_name(self, value):
        value = " ".join(value.split())
        if not value:
            raise serializers.ValidationError(_("City name is required."))
        return value

    def validate(self, attrs):
        user = self.context["request"].user
        if user.pickup_cities.count() >= MAX_PICKUP_CITIES:
            raise serializers.ValidationError(_("You can add up to {max} pickup cities.").format(max=MAX_PICKUP_CITIES))
        if user.pickup_cities.filter(name__iexact=attrs["name"]).exists():
            raise serializers.ValidationError(_("This city is already in your list."))
        if not (-90 <= attrs["latitude"] <= 90 and -180 <= attrs["longitude"] <= 180):
            raise serializers.ValidationError(_("Invalid coordinates."))
        return attrs


class PublicProfileSerializer(serializers.ModelSerializer):
    """What other users may see about someone (no email). Counts come from annotations in the view."""

    selling_count = serializers.IntegerField(read_only=True)
    wishlist_count = serializers.IntegerField(read_only=True)
    pickup_cities = serializers.SlugRelatedField(slug_field="name", many=True, read_only=True)
    blocked_by_me = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            "id",
            "display_name",
            "gender",
            "date_joined",
            "selling_count",
            "wishlist_count",
            "pickup_cities",
            "blocked_by_me",
        )

    def get_blocked_by_me(self, obj) -> bool:
        return Block.objects.filter(blocker=self.context["request"].user, blocked=obj).exists()
