"""Base Django settings for MyMedia."""
from pathlib import Path
import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env(
    DEBUG=(bool, False),
)
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("DJANGO_SECRET_KEY", default="dev-insecure-secret-key-change-in-prod")
API_ACCESS_KEY = env("API_ACCESS_KEY", default="dev-access-key-change-in-prod")

SUPABASE_URL = env("SUPABASE_URL", default="")
SUPABASE_PUBLISHABLE_KEY = env("SUPABASE_PUBLISHABLE_KEY", default="")
SUPABASE_SECRET_KEY = env("SUPABASE_SECRET_KEY", default="")
SUPABASE_JWKS_URL = env("SUPABASE_JWKS_URL", default="")

DEBUG = env("DEBUG", default=False)
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Third-party
    "rest_framework",
    "corsheaders",
    "django_filters",
    "drf_spectacular",
    # Local apps
    "apps.common",
    "apps.profile",
    "apps.videos",
    "apps.scripts",
    "apps.parts",
    "apps.media",
    "apps.insights",
    "apps.library",
    "apps.calendar_plan",
    "apps.publishing",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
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
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASES = {
    "default": env.db("DATABASE_URL", default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}"),
}

_db_url = str(DATABASES["default"].get("NAME", "")) + " " + env("DATABASE_URL", default="")
if "postgres" in DATABASES["default"].get("ENGINE", ""):
    DATABASES["default"]["CONN_MAX_AGE"] = env.int("DB_CONN_MAX_AGE", default=60)
    if ":6543" in _db_url:
        DATABASES["default"]["DISABLE_SERVER_SIDE_CURSORS"] = True
    if "supabase." in _db_url:
        options = DATABASES["default"].setdefault("OPTIONS", {})
        options.setdefault("sslmode", "require")

AUTH_PASSWORD_VALIDATORS = []

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "/private-media/"
MEDIA_ROOT = BASE_DIR / "private_media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "apps.common.authentication.AccessKeyAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "apps.common.authentication.HasAccessKeyPermission",
    ],
    "DEFAULT_PAGINATION_CLASS": "apps.common.pagination.StandardResultsPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],
    "DEFAULT_THROTTLE_CLASSES": [
        "apps.common.throttling.AccessKeyRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "access_key": "300/minute",
        "upload": "30/minute",
    },
    "EXCEPTION_HANDLER": "apps.common.exceptions.custom_exception_handler",
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "MyMedia API",
    "DESCRIPTION": "Single-user content studio backend API (v1)",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "SWAGGER_UI_SETTINGS": {
        "docExpansion": "none",
        "filter": True,
        "persistAuthorization": True,
    },
    "POSTPROCESSING_HOOKS": [
        "drf_spectacular.hooks.postprocess_schema_enums",
        "apps.common.schema_hooks.tag_endpoints_by_feature",
    ],
}

# Validation and limits (Section 13 - configurable on the server)
VALIDATION_LIMITS = {
    "TITLE_MIN_LENGTH": 1,
    "TITLE_MAX_LENGTH": 120,
    "PART_DURATION_MIN_S": 1,
    "PART_DURATION_MAX_S": 60,
    "CAPTION_MAX_LENGTH": 2200,
    "IMAGE_EXTENSIONS": ["jpg", "jpeg", "png", "webp"],
    "IMAGE_MAX_BYTES": 10 * 1024 * 1024,  # 10 MB
    "VIDEO_EXTENSIONS": ["mp4", "mov"],
    "VIDEO_MAX_BYTES": 200 * 1024 * 1024,  # 200 MB
    "AUDIO_EXTENSIONS": ["mp3", "m4a", "wav"],
    "AUDIO_MAX_BYTES": 25 * 1024 * 1024,  # 25 MB
    "SIGNED_LINK_EXPIRY_SECONDS": 3600,  # 1 hour
    "TRASH_RETENTION_DAYS": 30,
}

# Celery
CELERY_BROKER_URL = env("CELERY_BROKER_URL", default="redis://localhost:6379/0")
CELERY_RESULT_BACKEND = env("CELERY_RESULT_BACKEND", default="redis://localhost:6379/0")
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = TIME_ZONE

# Instagram & encryption
TOKEN_ENCRYPTION_KEY = env("TOKEN_ENCRYPTION_KEY", default="")
INSTAGRAM_APP_ID = env("INSTAGRAM_APP_ID", default="")
INSTAGRAM_APP_SECRET = env("INSTAGRAM_APP_SECRET", default="")
INSTAGRAM_REDIRECT_URI = env("INSTAGRAM_REDIRECT_URI", default="http://localhost:8000/api/v1/instagram/callback/")
INSTAGRAM_GRAPH_API_BASE = "https://graph.instagram.com"
