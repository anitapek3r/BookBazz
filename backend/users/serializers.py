from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils.translation import gettext as _
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied, Throttled
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer, TokenRefreshSerializer

from safety.models import Block

from . import logins, passwords, pictures
from .models import MAX_PICKUP_CITIES, PickupCity

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    picture = serializers.SerializerMethodField()
    is_demo = serializers.SerializerMethodField()  # shared by all visitors: some settings are closed

    class Meta:
        model = User
        fields = ("id", "email", "display_name", "gender", "picture", "is_demo", "date_joined")
        read_only_fields = ("id", "email", "date_joined")
        # once chosen, gender can be changed but not cleared
        extra_kwargs = {"gender": {"allow_blank": False}}

    def get_picture(self, obj):
        return pictures.picture_url(obj)

    def get_is_demo(self, obj) -> bool:
        return passwords.is_demo(obj)

    def validate_display_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError(_("Display name cannot be empty."))
        if self.instance and value != self.instance.display_name:
            refuse_demo(self.instance)
        return value


def refuse_demo(user) -> None:
    if passwords.is_demo(user):
        raise PermissionDenied(_("The demo account is shared, so this can't be changed here."))


class CurrentPasswordSerializer(serializers.Serializer):
    """Asks for the password again before a serious change."""

    current_password = serializers.CharField()

    def validate(self, attrs):
        user = self.context["request"].user
        refuse_demo(user)
        if not user.check_password(attrs["current_password"]):
            raise serializers.ValidationError({"detail": _("That isn't your current password.")})
        return attrs


class ChangePasswordSerializer(CurrentPasswordSerializer):
    password = serializers.CharField()

    def validate(self, attrs):
        attrs = super().validate(attrs)
        try:
            validate_password(attrs["password"], user=self.context["request"].user)
        except DjangoValidationError as e:
            raise serializers.ValidationError({"password": e.messages}) from e
        return attrs


class PictureSerializer(serializers.Serializer):
    image = serializers.FileField()  # users/pictures.py decides whether it is a photo

    def validate_image(self, image):
        if image.size > pictures.MAX_PICTURE_MB * 1024 * 1024:
            raise serializers.ValidationError(_("Photos must be at most {mb} MB.").format(mb=pictures.MAX_PICTURE_MB))
        return image


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, style={"input_type": "password"})

    class Meta:
        model = User
        fields = ("id", "email", "display_name", "gender", "password")
        read_only_fields = ("id",)
        # validate_email checks uniqueness (case-insensitive) with a clear, translated message, instead of the
        # model's generic "User with this email address already exists."
        extra_kwargs = {"email": {"validators": []}, "gender": {"required": True, "allow_blank": False}}

    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError(_("An account with this email already exists."))
        return value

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
        return User.objects.create_user(**validated_data)


class EmailTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Login with email (case-insensitive) + password; also returns the user."""

    def validate(self, attrs):
        attrs[self.username_field] = attrs.get(self.username_field, "").strip().lower()
        if logins.must_wait(self.context["request"], attrs[self.username_field]):
            raise Throttled(detail=_("Too many wrong passwords. Try again in 15 minutes."))
        try:
            data = super().validate(attrs)
        except AuthenticationFailed:
            user = User.objects.filter(email=attrs[self.username_field], is_active=False).first()
            if user and user.check_password(attrs["password"]):  # only its owner learns this
                raise PermissionDenied(_("This account is suspended.")) from None
            raise
        data["user"] = UserSerializer(self.user).data
        return data


class CurrentRefreshSerializer(TokenRefreshSerializer):
    """Refuses a refresh token from before the password was changed (or of a deleted account): log in again."""

    def validate(self, attrs):
        token = self.token_class(attrs["refresh"])
        user = User.objects.filter(pk=token.get("user_id")).first()
        if user is None or not passwords.login_is_current(token, user):
            raise AuthenticationFailed(_("Log in again."))
        return super().validate(attrs)


class ContactSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=120)
    message = serializers.CharField(max_length=5000)
    email = serializers.EmailField()  # where the answer goes


class ForgotPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()


class ResetPasswordSerializer(serializers.Serializer):
    """{key, password}: `key` is what comes after "#" in the emailed link."""

    key = serializers.CharField(allow_blank=True)
    password = serializers.CharField()  # drops spaces around it, like sign-up and login

    def validate(self, attrs):
        user = passwords.user_from_key(attrs["key"])
        if user is None:
            raise serializers.ValidationError({"detail": _("This link doesn't work any more. Ask for a new one.")})
        try:
            validate_password(attrs["password"], user=user)
        except DjangoValidationError as e:
            raise serializers.ValidationError({"password": e.messages}) from e
        return {"user": user, "password": attrs["password"]}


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
    picture = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            "id",
            "display_name",
            "gender",
            "picture",
            "date_joined",
            "selling_count",
            "wishlist_count",
            "pickup_cities",
            "blocked_by_me",
        )

    def get_picture(self, obj):
        return pictures.picture_url(obj)

    def get_blocked_by_me(self, obj) -> bool:
        return Block.objects.filter(blocker=self.context["request"].user, blocked=obj).exists()
