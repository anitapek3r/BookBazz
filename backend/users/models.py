from django.conf import settings
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models


class UserManager(BaseUserManager):
    """Manager for a user model that logs in with email instead of username."""

    use_in_migrations = True

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError("Users must have an email address.")
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        if not extra_fields["is_staff"] or not extra_fields["is_superuser"]:
            raise ValueError("Superuser must have is_staff=True and is_superuser=True.")
        return self._create_user(email, password, **extra_fields)


class User(AbstractUser):
    """BookBazz user. Logs in with email + password; `display_name` is shown to others."""

    class Gender(models.TextChoices):
        # Only for grammar: Hebrew writes "you" and verbs differently for a man and a woman. "" = not chosen yet
        # (accounts from before 2026-12-16; the site asks them once).
        MALE = "M", "Male"
        FEMALE = "F", "Female"

    username = None
    email = models.EmailField("email address", unique=True)
    display_name = models.CharField(max_length=50)
    gender = models.CharField(max_length=1, choices=Gender.choices, blank=True)
    # The site language at sign-up / last login: emails are written in it.
    language = models.CharField(max_length=2, default="en")
    email_confirmed_at = models.DateTimeField(null=True, blank=True)
    # Which terms of use and privacy policy they agreed to (settings.TERMS_VERSION), and when. "" = never asked yet.
    terms_version = models.CharField(max_length=10, blank=True)
    terms_accepted_at = models.DateTimeField(null=True, blank=True)
    # Part of every login token; raising it logs the account out on every device (users/tokens.py).
    session_version = models.PositiveIntegerField(default=0, editable=False)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["display_name"]

    objects = UserManager()

    def __str__(self):
        return f"{self.display_name} <{self.email}>"

    @property
    def needs_email_confirmation(self) -> bool:
        return settings.REQUIRE_CONFIRMED_EMAIL and self.email_confirmed_at is None

    @property
    def needs_terms(self) -> bool:
        """An older account, or the terms changed since: the website asks once. Nobody agrees for a shared account."""
        return not self.is_demo and self.terms_version != settings.TERMS_VERSION

    @property
    def is_demo(self) -> bool:
        """A shared demo reader (anyone can log in with "Try the demo"): its login details can't be changed."""
        return self.email.endswith("@" + settings.DEMO_EMAIL_DOMAIN)


MAX_PICKUP_CITIES = 5


class PickupCity(models.Model):
    """
    A city where a seller can hand over books (up to MAX_PICKUP_CITIES per user).
    Picked from OpenStreetMap search (users/places.py), so it has coordinates for "books near me" in the Market.
    """

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="pickup_cities")
    name = models.CharField(max_length=100)  # short name shown on listings, e.g. "Haifa"
    full_name = models.CharField(max_length=255, blank=True)  # e.g. "Haifa, Haifa District, Israel"
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [models.UniqueConstraint(fields=["user", "name"], name="unique_city_per_user")]

    def __str__(self):
        return f"{self.name} ({self.user.display_name})"
