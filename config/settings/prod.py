"""Production settings for MyMedia (Render)."""
import os

from .base import *  # noqa: F401, F403

DEBUG = False

# Allow Render hostname automatically
RENDER_EXTERNAL_HOSTNAME = os.environ.get("RENDER_EXTERNAL_HOSTNAME")
ALLOWED_HOSTS = list(
    dict.fromkeys(
        [
            *ALLOWED_HOSTS,  # noqa: F405
            "mymedia-ozc5.onrender.com",
            ".onrender.com",
            *([RENDER_EXTERNAL_HOSTNAME] if RENDER_EXTERNAL_HOSTNAME else []),
        ]
    )
)

# Serve static files via WhiteNoise
MIDDLEWARE = [
    MIDDLEWARE[0],  # noqa: F405
    "whitenoise.middleware.WhiteNoiseMiddleware",
    *MIDDLEWARE[1:],  # noqa: F405
]
_supabase_bucket = os.environ.get("SUPABASE_STORAGE_BUCKET", "")
_supabase_s3_endpoint = os.environ.get("SUPABASE_S3_ENDPOINT", "")
if _supabase_bucket and _supabase_s3_endpoint:
    STORAGES = {
        "default": {
            "BACKEND": "storages.backends.s3.S3Storage",
            "OPTIONS": {
                "bucket_name": _supabase_bucket,
                "endpoint_url": _supabase_s3_endpoint,
                "access_key": os.environ.get("SUPABASE_S3_ACCESS_KEY", ""),
                "secret_key": os.environ.get("SUPABASE_S3_SECRET_KEY", ""),
                "region_name": os.environ.get("SUPABASE_S3_REGION", "eu-west-1"),
                "default_acl": None,
                "querystring_auth": True,
            },
        },
        "staticfiles": {
            "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
        },
    }
else:
    STORAGES = {
        "default": {
            "BACKEND": "django.core.files.storage.FileSystemStorage",
        },
        "staticfiles": {
            "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
        },
    }

SECURE_SSL_REDIRECT = env.bool("SECURE_SSL_REDIRECT", default=True)  # noqa: F405
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"

CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS", default=[])  # noqa: F405
if not CORS_ALLOWED_ORIGINS:
    CORS_ALLOW_ALL_ORIGINS = True

INSTAGRAM_REDIRECT_URI = env(  # noqa: F405
    "INSTAGRAM_REDIRECT_URI",
    default="https://mymedia-ozc5.onrender.com/api/v1/instagram/callback/",
)
