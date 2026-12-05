from urllib.parse import urlsplit

from .base import *  # noqa: F403

DEBUG = False

# HTTPS is terminated by the reverse proxy (Coolify), which always sets
# X-Forwarded-Proto. Trusting it lets Django know requests are secure, which
# enables its strict CSRF referer checks and HTTPS-only redirect validation.
# Only safe because the app is never reachable except through that proxy.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True

# HSTS is opt-in: once a browser has seen it, it refuses plain HTTP for the
# whole period and it cannot be taken back early. Set KMSTCA_HSTS_SECONDS
# (e.g. 31536000 for a year) once HTTPS is confirmed working everywhere.
SECURE_HSTS_SECONDS = env.int("HSTS_SECONDS", 0)  # noqa: F405

# S3-compatible storage
STORAGES = {
    "default": {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {"bucket_name": env("STORAGE_BUCKET_USER_CONTENT")},
    },
    "staticfiles": {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {"bucket_name": env("STORAGE_BUCKET_STATIC")},
    },
}
AWS_S3_ENDPOINT_URL = env("S3_ENDPOINT_URL")
AWS_S3_ACCESS_KEY_ID = env("S3_ACCESS_KEY")
AWS_S3_SECRET_ACCESS_KEY = env("S3_SECRET_KEY")
AWS_DEFAULT_ACL = "public-read"
AWS_S3_SIGNATURE_VERSION = "s3"
AWS_QUERYSTRING_AUTH = False

# Static files and uploads are served from the S3 host; allow it in the CSP.
_s3 = urlsplit(AWS_S3_ENDPOINT_URL)
CSP_ASSET_SOURCES = [f"{_s3.scheme}://{_s3.netloc}", f"{_s3.scheme}://*.{_s3.netloc}"]
for _directive in ("script-src", "style-src", "font-src", "img-src", "media-src"):
    SECURE_CSP_REPORT_ONLY[_directive] = [  # noqa: F405
        *SECURE_CSP_REPORT_ONLY[_directive],  # noqa: F405
        *CSP_ASSET_SOURCES,
    ]

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {"format": "{levelname} {asctime} {module} {message}", "style": "{"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "verbose"},
    },
    "loggers": {
        "django": {"handlers": ["console"], "level": "WARNING", "propagate": True}
    },
}
