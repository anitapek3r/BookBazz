from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .models import MAX_PICKUP_CITIES, PickupCity

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "email", "display_name", "date_joined")
        read_only_fields = ("id", "email", "date_joined")


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, style={"input_type": "password"})

    class Meta:
        model = User
        fields = ("id", "email", "display_name", "password")
        read_only_fields = ("id",)

    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value

    def validate_display_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Display name cannot be empty.")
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
        data = super().validate(attrs)
        data["user"] = UserSerializer(self.user).data
        return data


class PickupCitySerializer(serializers.ModelSerializer):
    class Meta:
        model = PickupCity
        fields = ("id", "name", "full_name", "latitude", "longitude")

    def validate_name(self, value):
        value = " ".join(value.split())
        if not value:
            raise serializers.ValidationError("City name is required.")
        return value

    def validate(self, attrs):
        user = self.context["request"].user
        if user.pickup_cities.count() >= MAX_PICKUP_CITIES:
            raise serializers.ValidationError(f"You can add up to {MAX_PICKUP_CITIES} pickup cities.")
        if user.pickup_cities.filter(name__iexact=attrs["name"]).exists():
            raise serializers.ValidationError("This city is already in your list.")
        if not (-90 <= attrs["latitude"] <= 90 and -180 <= attrs["longitude"] <= 180):
            raise serializers.ValidationError("Invalid coordinates.")
        return attrs


class PublicProfileSerializer(serializers.ModelSerializer):
    """What other users may see about someone (no email). Counts come from annotations in the view."""

    selling_count = serializers.IntegerField(read_only=True)
    wishlist_count = serializers.IntegerField(read_only=True)
    pickup_cities = serializers.SlugRelatedField(slug_field="name", many=True, read_only=True)

    class Meta:
        model = User
        fields = ("id", "display_name", "date_joined", "selling_count", "wishlist_count", "pickup_cities")
