"""Django settings for BUET CE'25 Routine Tracker."""
import mimetypes
import os
import re
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

mimetypes.add_type("application/manifest+json", ".webmanifest")

BASE_DIR = Path(__file__).resolve().parent.parent.parent  # Civil Routine/
BACKEND_DIR = BASE_DIR / "backend"
FRONTEND_DIST_DIR = BACKEND_DIR / "frontend_dist"

load_dotenv(BASE_DIR / ".env")


def env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def env_list(name: str, default: str = "") -> list[str]:
    raw = os.getenv(name, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


DEBUG = env_bool("DJANGO_DEBUG", False)
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "").strip()
if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = "dev-only-insecure-secret-key-change-in-env"
    else:
        raise ImproperlyConfigured("DJANGO_SECRET_KEY must be set when DJANGO_DEBUG is False.")

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost")
CSRF_TRUSTED_ORIGINS = env_list(
    "CSRF_TRUSTED_ORIGINS",
    "http://127.0.0.1:8000,http://localhost:8000",
)

APP_VERSION = os.getenv("APP_VERSION", "1.0.0").strip() or "1.0.0"

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Third-party
    "rest_framework",
    "drf_spectacular",
    # Local apps
    "apps.core",
    "apps.accounts",
    "apps.academics",
    "apps.routine",
    "apps.notices",
    "apps.push",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [FRONTEND_DIST_DIR],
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

# Database: SQLite by default; switch to PostgreSQL by setting DATABASE_URL
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
if DATABASE_URL:
    DATABASES = {
        "default": dj_database_url.parse(
            DATABASE_URL,
            conn_max_age=60,
            conn_health_checks=True,
        )
    }
else:
    sqlite_path = os.getenv("SQLITE_PATH", "").strip() or str(BASE_DIR / "db.sqlite3")
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": sqlite_path,
            "OPTIONS": {
                "timeout": 20,
            },
        }
    }

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = os.getenv("TIME_ZONE", "Asia/Dhaka").strip() or "Asia/Dhaka"
USE_I18N = True
USE_TZ = True

# Static files (Django Admin + OpenAPI UI) and Vite build output
STATIC_URL = "/static/"
STATIC_ROOT = BACKEND_DIR / "staticfiles"

STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}

# Serve built Vite SPA output directly from Python/WhiteNoise (no Node in production).
WHITENOISE_ROOT = FRONTEND_DIST_DIR
WHITENOISE_INDEX_FILE = False  # SPA fallback handled by Django view for deep links
WHITENOISE_MIMETYPES = {
    ".webmanifest": "application/manifest+json",
}

_HASHED_ASSET_RE = re.compile(r"(?:^|/)assets/.+-[A-Za-z0-9_-]{6,}\.[A-Za-z0-9]+$")


def whitenoise_add_headers(headers, path, url):
    if url.endswith("/sw.js") or url == "/sw.js":
        headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        headers["Service-Worker-Allowed"] = "/"
    elif url.endswith("/index.html") or url in {"/", "/manifest.webmanifest"}:
        headers["Cache-Control"] = "no-cache, must-revalidate"
    elif _HASHED_ASSET_RE.search(url):
        headers["Cache-Control"] = "public, max-age=31536000, immutable"
    headers.setdefault("X-Content-Type-Options", "nosniff")


WHITENOISE_ADD_HEADERS_FUNCTION = whitenoise_add_headers

# Media uploads (notice attachments, stored under random UUID filenames)
MEDIA_URL = "/media/"
MEDIA_ROOT = Path(os.getenv("MEDIA_ROOT", "").strip() or (BACKEND_DIR / "media"))
MAX_ATTACHMENT_BYTES = 5 * 1024 * 1024  # 5 MB

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Session / cookie security
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_HTTPONLY = False  # Vue SPA reads csrftoken cookie to set X-CSRFToken header
SESSION_COOKIE_AGE = 60 * 60 * 24 * 14  # 14 days for CRs

if not DEBUG:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", True)
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_HSTS_SECONDS = int(os.getenv("DJANGO_HSTS_SECONDS", "31536000"))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = False
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_REFERRER_POLICY = "same-origin"
    X_FRAME_OPTIONS = "DENY"
else:
    SESSION_COOKIE_SECURE = False
    CSRF_COOKIE_SECURE = False
    SECURE_SSL_REDIRECT = False

# Rate limiting (DB-backed so no Redis is required)
LOGIN_MAX_ATTEMPTS = int(os.getenv("LOGIN_MAX_ATTEMPTS", "8"))
LOGIN_WINDOW_MINUTES = int(os.getenv("LOGIN_WINDOW_MINUTES", "15"))
PUSH_MAX_REG_PER_WINDOW = int(os.getenv("PUSH_MAX_REG_PER_WINDOW", "20"))
PUSH_WINDOW_MINUTES = int(os.getenv("PUSH_WINDOW_MINUTES", "10"))

# Firebase configuration (service account path MUST be outside repo/static/media)
SITE_URL = os.getenv("SITE_URL", "").strip().rstrip("/")
FIREBASE_CREDENTIALS_PATH = os.getenv("FIREBASE_CREDENTIALS_PATH", "").strip()
FIREBASE_PROJECT_ID = os.getenv("FIREBASE_PROJECT_ID", "").strip()
FIREBASE_WEB_CONFIG = {
    "apiKey": os.getenv("FIREBASE_API_KEY", "").strip(),
    "authDomain": os.getenv("FIREBASE_AUTH_DOMAIN", "").strip(),
    "projectId": FIREBASE_PROJECT_ID,
    "storageBucket": os.getenv("FIREBASE_STORAGE_BUCKET", "").strip(),
    "messagingSenderId": os.getenv("FIREBASE_MESSAGING_SENDER_ID", "").strip(),
    "appId": os.getenv("FIREBASE_APP_ID", "").strip(),
}
FIREBASE_VAPID_KEY = os.getenv("FIREBASE_VAPID_KEY", "").strip()
FCM_REQUEST_TIMEOUT_SECONDS = int(os.getenv("FCM_REQUEST_TIMEOUT_SECONDS", "10"))

# Django REST Framework
REST_FRAMEWORK = {
    # Session auth now; Token/JWT auth class can be appended later for a future Android app
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.AllowAny",
    ],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_PAGINATION_CLASS": "apps.core.pagination.StandardPagination",
    "PAGE_SIZE": 20,
    "EXCEPTION_HANDLER": "apps.core.exceptions.api_exception_handler",
    "DATETIME_FORMAT": "iso-8601",
    "DATE_FORMAT": "%Y-%m-%d",
    "TIME_FORMAT": "%H:%M",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "BUET CE'25 Routine Tracker API",
    "DESCRIPTION": (
        "Versioned REST API for CE'25 Routine (Sections A, B, C). "
        "Public reads require no login; CR writes use session + CSRF authentication "
        "(ready for token authentication in a future Android app)."
    ),
    "VERSION": APP_VERSION,
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
}

# Business rules from spec
CT_DEFAULT_DURATION_MINUTES = 30
