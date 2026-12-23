from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models

# The demo readers (seed_demo) have addresses here. The domain doesn't exist, so nothing is ever emailed to them.
DEMO_DOMAIN = "demo.bookbazz.app"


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
    picture = models.ImageField(upload_to="profiles/", blank=True)  # "" = the mascot; written only by users/pictures.py

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["display_name"]

    objects = UserManager()

    def __str__(self):
        return f"{self.display_name} <{self.email}>"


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
