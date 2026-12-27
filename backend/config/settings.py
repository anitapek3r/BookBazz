"""
Django settings for the BookBazz backend.

All secrets and environment-specific values come from environment variables
(or a local `.env` file — see `.env.example`). Never commit `.env`.
"""

from datetime import timedelta
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env(
    DEBUG=(bool, False),
    ALLOWED_HOSTS=(list, ["localhost", "127.0.0.1"]),
    CORS_ALLOWED_ORIGINS=(list, ["http://localhost:5173", "http://127.0.0.1:5173"]),
    CORS_ALLOWED_ORIGIN_REGEXES=(list, []),
)
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("SECRET_KEY")
DEBUG = env("DEBUG")
ALLOWED_HOSTS = env("ALLOWED_HOSTS")
CSRF_TRUSTED_ORIGINS = []

# On Render these are set automatically (e.g. bookbazz-api.onrender.com / https://bookbazz-api.onrender.com).
RENDER_EXTERNAL_HOSTNAME = env("RENDER_EXTERNAL_HOSTNAME", default="")
if RENDER_EXTERNAL_HOSTNAME:
    ALLOWED_HOSTS.append(RENDER_EXTERNAL_HOSTNAME)
    CSRF_TRUSTED_ORIGINS.append(f"https://{RENDER_EXTERNAL_HOSTNAME}")  # the /admin/ login form
BEHIND_CLOUDFLARE = bool(RENDER_EXTERNAL_HOSTNAME)  # whose word to take for a visitor's address (config/visitors.py)

# --------------------------------------------------------------------------- apps

INSTALLED_APPS = [
    "daphne",  # must be first: makes `runserver` serve ASGI (HTTP + WebSockets)
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # third party
    "rest_framework",
    "rest_framework_simplejwt",
    "corsheaders",
    "django_filters",
    "channels",
    # BookBazz apps
    "users",
    "books",
    "chat",
    "ai",
    "safety",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",  # picks English or Hebrew from the Accept-Language header
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

if not DEBUG:
    # Production: WhiteNoise serves /static/ (the admin's CSS/JS) from STATIC_ROOT, filled by `collectstatic`.
    # (In development `runserver` serves static files itself.)
    MIDDLEWARE.insert(1, "whitenoise.middleware.WhiteNoiseMiddleware")

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# --------------------------------------------------------------------------- realtime (Django Channels)
# Production: set REDIS_URL so several server processes can share WebSocket groups.
# Development/tests: in-memory layer (one process only).

REDIS_URL = env("REDIS_URL", default="")
CHANNEL_LAYERS = {
    "default": (
        {"BACKEND": "channels_redis.core.RedisChannelLayer", "CONFIG": {"hosts": [REDIS_URL]}}
        if REDIS_URL
        else {"BACKEND": "channels.layers.InMemoryChannelLayer"}
    )
}

# --------------------------------------------------------------------------- database
# SQLite by default (dev). In production set DATABASE_URL=postgres://...

DATABASES = {
    "default": env.db("DATABASE_URL", default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}"),
}
# Under ASGI (Daphne) Django opens a fresh connection per request (CONN_MAX_AGE stays 0), which also suits Neon:
# its free database sleeps when idle and wakes on the next connection.

# --------------------------------------------------------------------------- auth

AUTH_USER_MODEL = "users.User"
AUTHENTICATION_BACKENDS = ["users.logins.LimitedLoginBackend"]  # Django's own, plus a limit on wrong passwords

# In memory: lookups (covers, ISBN, cities) and the counters of all limits. Django keeps only 300 entries by default and
# then drops some at random, so a busy hour could wipe the counters.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "OPTIONS": {"MAX_ENTRIES": 20_000},
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 28,
}

# Development convenience: after logging in at /admin/, the browsable API at /api/... works in the browser too.
# Production uses JWT only.
if DEBUG:
    REST_FRAMEWORK["DEFAULT_AUTHENTICATION_CLASSES"].append("rest_framework.authentication.SessionAuthentication")

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=30),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "AUTH_HEADER_TYPES": ("Bearer",),
    # Tokens carry a fingerprint of the password: a new password ends every login made with the old one.
    "CHECK_REVOKE_TOKEN": True,
    "TOKEN_REFRESH_SERIALIZER": "users.serializers.CurrentRefreshSerializer",
}

# --------------------------------------------------------------------------- email ("Forgot your password?")
# On your computer the emails are printed in the terminal where `runserver` runs. In production set all of these
# (Brevo's free plan: 300 emails a day). Port 2525, because Render's free servers block 587.

PASSWORD_RESET_TIMEOUT = 60 * 60  # the link works for an hour
mail_server = env("EMAIL_HOST", default="")
mail_user = env("EMAIL_HOST_USER", default="")
mail_key = env("EMAIL_HOST_PASSWORD", default="")
mail_from = env("EMAIL_FROM", default="")  # the sender's address, verified at the email service
DEFAULT_FROM_EMAIL = f"BookBazz <{mail_from or 'no-reply@localhost'}>"
mail_server_ready = all([mail_server, mail_user, mail_key, mail_from])
EMAIL_AVAILABLE = mail_server_ready or DEBUG  # not available: the page says so instead of promising an email
# Who gets the messages of "Contact us" on the About page. Never sent to a browser. Empty = the sender's address.
CONTACT_EMAIL = env("CONTACT_EMAIL", default="") or mail_from
EMAIL_IN_BACKGROUND = not DEBUG
SHOW_EMAIL_LINKS = DEBUG and not mail_server_ready  # printed Hebrew emails are encoded, so print the link by itself too
if mail_server_ready:
    MAILERS = {
        "default": {
            "BACKEND": "django.core.mail.backends.smtp.EmailBackend",
            "OPTIONS": {
                "host": mail_server,
                "port": env.int("EMAIL_PORT", default=2525),
                "username": mail_user,
                "password": mail_key,
                "use_tls": True,
                "timeout": 15,
            },
        }
    }
else:
    # Never print them in production: a link opens an account, and logs are kept.
    MAILERS = {"default": {"BACKEND": f"django.core.mail.backends.{'console' if DEBUG else 'dummy'}.EmailBackend"}}

# The website's address, for the links in emails. Never taken from the request: a visitor could fake it.
FRONTEND_URL = env("FRONTEND_URL", default="http://localhost:5173").rstrip("/")

# --------------------------------------------------------------------------- CORS (which sites may call the API)
# Local: the React dev server. Production: the frontend site, e.g. CORS_ALLOWED_ORIGINS=https://bookbazz.onrender.com,
# or a pattern (CORS_ALLOWED_ORIGIN_REGEXES) when the exact address isn't known before the first deploy.
# The live-chat WebSocket uses the same lists (config/websocket.py).

CORS_ALLOWED_ORIGINS = env("CORS_ALLOWED_ORIGINS")
CORS_ALLOWED_ORIGIN_REGEXES = env("CORS_ALLOWED_ORIGIN_REGEXES")

# --------------------------------------------------------------------------- outside APIs (all free, all optional)

# "Try the demo" on the login page logs in as this account (seed_demo creates it). "" turns the button off
# (a real site without demo data).
DEMO_LOGIN_EMAIL = env("DEMO_LOGIN_EMAIL", default="noa@demo.bookbazz.app")

# The AI behind Bazz, "Read the cover" and "Photo of a shelf" (ai app). OpenRouter is used when its key is set (paid per use), else Google
# Gemini's free tier. Without either, the rest of the site works and Bazz says he can't answer right now.
OPENROUTER_API_KEY = env("OPENROUTER_API_KEY", default="")
OPENROUTER_MODEL = env("OPENROUTER_MODEL", default="anthropic/claude-haiku-5.5")
# "Photo of a shelf" needs better eyes: about 1.5 cents a photo, measured in docs/spiral/turn-1.md
OPENROUTER_SHELF_MODEL = env("OPENROUTER_SHELF_MODEL", default="anthropic/claude-sonnet-5.6")
GEMINI_API_KEY = env("GEMINI_API_KEY", default="")
GEMINI_MODEL = env("GEMINI_MODEL", default="gemini-3.5-flash")
# For the whole site together, so nobody can use up the credits in one day (a photo of a shelf counts as 5)
AI_REQUESTS_PER_DAY = env.int("AI_REQUESTS_PER_DAY", default=1000)
# Google Books works without a key; a key only raises the daily limit.
GOOGLE_BOOKS_API_KEY = env("GOOGLE_BOOKS_API_KEY", default="")

# --------------------------------------------------------------------------- i18n

LANGUAGE_CODE = "en"
# The site's two languages. The React app sends Accept-Language: en|he with every request; error messages,
# Bazz's answers and city names come back in that language. Translations: locale/he/LC_MESSAGES/django.po
# (compiled with `python scripts/compile_translations.py`).
LANGUAGES = [("en", "English"), ("he", "Hebrew")]
LOCALE_PATHS = [BASE_DIR / "locale"]
TIME_ZONE = "Asia/Jerusalem"
USE_I18N = True
USE_TZ = True

# --------------------------------------------------------------------------- static & media

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"  # `collectstatic` puts the admin's files here; WhiteNoise serves them
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

# Uploaded photos: the local media/ folder, or Cloudinary when CLOUDINARY_URL is set (production — a free Render
# server forgets its files on every restart). See config/storage.py.
CLOUDINARY_URL = env("CLOUDINARY_URL", default="")
STORAGES = {
    "default": {
        "BACKEND": (
            "config.storage.CloudinaryMediaStorage" if CLOUDINARY_URL else "django.core.files.storage.FileSystemStorage"
        )
    },
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}

# --------------------------------------------------------------------------- production security
# Render terminates HTTPS and forwards plain HTTP with X-Forwarded-Proto: trust it, and only send cookies over HTTPS.

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 60 * 60 * 24 * 365  # browsers remember to use only HTTPS here

# --------------------------------------------------------------------------- logging
# Everything to the console, so it shows up in Render's "Logs" tab (Django hides errors there by default).

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"simple": {"format": "{levelname} {name}: {message}", "style": "{"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "simple"}},
    "root": {"handlers": ["console"], "level": "WARNING"},
    "loggers": {
        "django": {"handlers": ["console"], "level": env("DJANGO_LOG_LEVEL", default="INFO"), "propagate": False},
        "ai": {"handlers": ["console"], "level": "INFO", "propagate": False},
    },
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
