"""
Django settings for the BookBazz backend.

All secrets and environment-specific values come from environment variables
(or a local `.env` file — see `.env.example`). Never commit `.env`.
"""

from datetime import timedelta
from pathlib import Path

import environ
from django.utils.csp import CSP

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
# A custom domain (e.g. https://api.bookbazz.com) for the /admin/ login form; the host itself goes in ALLOWED_HOSTS.
CSRF_TRUSTED_ORIGINS += env.list("CSRF_TRUSTED_ORIGINS", default=[])

# --------------------------------------------------------------------------- apps

INSTALLED_APPS = [
    "daphne",  # must be first: makes `runserver` serve ASGI (HTTP + WebSockets)
    "config.apps.BookBazzAdminConfig",  # the admin, with a second login step
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # third party
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",  # used refresh tokens can't be used again
    "corsheaders",
    "django_filters",
    "django_otp",
    "django_otp.plugins.otp_totp",  # codes from an authenticator app
    "django_otp.plugins.otp_static",  # backup codes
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
    "django_otp.middleware.OTPMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

if not DEBUG:
    # Production: WhiteNoise serves /static/ (the admin's CSS/JS) from STATIC_ROOT, filled by `collectstatic`.
    # (In development `runserver` serves static files itself.)
    MIDDLEWARE.insert(1, "whitenoise.middleware.WhiteNoiseMiddleware")
    MIDDLEWARE.append("django.middleware.csp.ContentSecurityPolicyMiddleware")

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

# --------------------------------------------------------------------------- cache
# Remembers lookups (covers, cities) and counts tries for the rate limits. With Redis the counts survive a restart.

if REDIS_URL:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": REDIS_URL}}

# --------------------------------------------------------------------------- database
# SQLite by default (dev). In production set DATABASE_URL=postgres://...

DATABASES = {
    "default": env.db("DATABASE_URL", default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}"),
}
# Under ASGI (Daphne) Django opens a fresh connection per request (CONN_MAX_AGE stays 0), which also suits Neon:
# its free database sleeps when idle and wakes on the next connection.

# --------------------------------------------------------------------------- auth

AUTH_USER_MODEL = "users.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "users.authentication.SessionJWTAuthentication",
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
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=14),  # without a visit; every refresh starts a new 14 days
    "ROTATE_REFRESH_TOKENS": True,  # each refresh token works once and is replaced by a new one
    "BLACKLIST_AFTER_ROTATION": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
}

# The header in which the host's proxy gives the visitor's real address (login limits, config/throttling.py).
# Render: CF-Connecting-IP. Leave empty when there is no such proxy: otherwise anyone could make one up.
CLIENT_IP_HEADER = env("CLIENT_IP_HEADER", default="")

# --------------------------------------------------------------------------- email
# Confirming an address, a new password, security notices (users/mail.py). On your computer the emails are printed in
# the terminal. In production set EMAIL_HOST and the rest (e.g. Brevo). Port 2525: Render's free servers block 587.

mail_server = env("EMAIL_HOST", default="")
EMAIL_AVAILABLE = bool(mail_server) or DEBUG
EMAIL_IN_BACKGROUND = not DEBUG
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="BookBazz <no-reply@localhost>")
if mail_server:
    MAILERS = {
        "default": {
            "BACKEND": "django.core.mail.backends.smtp.EmailBackend",
            "OPTIONS": {
                "host": mail_server,
                "port": env.int("EMAIL_PORT", default=2525),
                "username": env("EMAIL_HOST_USER", default=""),
                "password": env("EMAIL_HOST_PASSWORD", default=""),
                "use_tls": env.bool("EMAIL_USE_TLS", default=True),
                "timeout": 15,
            },
        }
    }
else:
    # Never print emails in production: the links in them open accounts, and logs are kept.
    MAILERS = {"default": {"BACKEND": f"django.core.mail.backends.{'console' if DEBUG else 'dummy'}.EmailBackend"}}

# The website's address, for links in emails. Never taken from the request: a visitor could fake it.
FRONTEND_URL = env("FRONTEND_URL", default="http://localhost:5173").rstrip("/")
# Where to tell the moderators about a new report ("" = only in /admin/).
MODERATION_EMAIL = env("MODERATION_EMAIL", default="")

# --------------------------------------------------------------------------- CORS (which sites may call the API)
# Local: the React dev server. Production: the frontend site, e.g. CORS_ALLOWED_ORIGINS=https://bookbazz.onrender.com,
# or a pattern (CORS_ALLOWED_ORIGIN_REGEXES) when the exact address isn't known before the first deploy.
# The live-chat WebSocket uses the same lists (config/websocket.py).

CORS_ALLOWED_ORIGINS = env("CORS_ALLOWED_ORIGINS")
CORS_ALLOWED_ORIGIN_REGEXES = env("CORS_ALLOWED_ORIGIN_REGEXES")
CORS_ALLOW_CREDENTIALS = True  # the website may send and receive the refresh cookie (users/sessions.py)

# --------------------------------------------------------------------------- demo site vs. real site
# One code base, two sites: the class project's demo (DEMO_MODE=true: demo readers are added on start, the login
# page has "Try the demo") and the real site (DEMO_MODE=false: no demo data, no demo login). Off in production
# unless set; on by default locally (DEBUG), so `runserver` keeps working as before.
DEMO_MODE = env.bool("DEMO_MODE", default=DEBUG)
# Demo readers' addresses. Reserved: nobody can sign up with it (on a real site a stranger could otherwise
# register the demo address, and "Try the demo" would log visitors into their account).
DEMO_EMAIL_DOMAIN = "demo.bookbazz.app"
# "Try the demo" logs in as this account (seed_demo creates it); only when DEMO_MODE is on. "" hides the button.
DEMO_LOGIN_EMAIL = env("DEMO_LOGIN_EMAIL", default=f"noa@{DEMO_EMAIL_DOMAIN}")
# New accounts must confirm their email before they add books, chat or trade. On for the real site; off for the demo,
# which has no email service.
REQUIRE_CONFIRMED_EMAIL = env.bool("REQUIRE_CONFIRMED_EMAIL", default=not DEMO_MODE)
# Keep the long-lived login token in an HTTP-only cookie instead of the page's storage (users/sessions.py).
# Needs the website and the API under one domain, so it is off for the demo (two *.onrender.com names).
REFRESH_COOKIE = env.bool("REFRESH_COOKIE", default=not DEMO_MODE)

# --------------------------------------------------------------------------- terms of use and privacy policy
# The date of the current texts (frontend/src/legal/, which shows the same date). Sign-up saves which version was
# agreed to. After a change that matters, set the new date in both places: everyone is asked again.
TERMS_VERSION = "2026-12-22"

# --------------------------------------------------------------------------- the admin (config/admin_site.py)

ADMIN_URL = env("ADMIN_URL", default="admin").strip("/") + "/"
# Ask staff for a code from an authenticator app. Set it up first: `python manage.py admin_2fa <email>`.
ADMIN_2FA = env.bool("ADMIN_2FA", default=not DEBUG and not DEMO_MODE)
OTP_TOTP_ISSUER = "BookBazz admin"

# --------------------------------------------------------------------------- outside APIs (all free, all optional)

# The AI behind Bazz and "Read the cover" (ai app). OpenRouter is used when its key is set (paid per use), else Google
# Gemini's free tier. Without either, the rest of the site works and Bazz says he can't answer right now.
OPENROUTER_API_KEY = env("OPENROUTER_API_KEY", default="")
OPENROUTER_MODEL = env("OPENROUTER_MODEL", default="anthropic/claude-haiku-5.5")
GEMINI_API_KEY = env("GEMINI_API_KEY", default="")
GEMINI_MODEL = env("GEMINI_MODEL", default="gemini-3.5-flash")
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
# The website's own headers are in render.yaml, and its Content Security Policy in frontend/vite.config.js.

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_SSL_REDIRECT = env.bool("SECURE_SSL_REDIRECT", default=True)
    SECURE_REDIRECT_EXEMPT = [r"^api/health/$"]  # Render checks it from inside, over plain HTTP
    # Browsers remember for this long to use HTTPS only. Raise to a year (31536000) once the real domain works.
    SECURE_HSTS_SECONDS = env.int("SECURE_HSTS_SECONDS", default=30 * 24 * 3600)
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SILENCED_SYSTEM_CHECKS = ["security.W021"]  # HSTS "preload" can hardly be undone: the owner's choice, later
    # What the pages of this server (the admin) may load. JSON answers don't load anything.
    SECURE_CSP = {
        "default-src": [CSP.SELF],
        "img-src": [CSP.SELF, "data:", "https://res.cloudinary.com"],
        "style-src": [CSP.SELF, CSP.UNSAFE_INLINE],
        "object-src": [CSP.NONE],
        "base-uri": [CSP.NONE],
        "form-action": [CSP.SELF],
        "frame-ancestors": [CSP.NONE],
    }

# --------------------------------------------------------------------------- error reports

SENTRY_DSN = env("SENTRY_DSN", default="")
if SENTRY_DSN:
    from config import monitoring

    monitoring.start(SENTRY_DSN, environment="demo" if DEMO_MODE else "real-site")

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
