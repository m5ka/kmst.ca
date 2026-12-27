from .base import *  # noqa: F403

DEBUG = True
LOCAL = False

EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

MEDIA_ROOT = BASE_DIR / "media"
MEDIA_URL = "/media/"

# Fast hashing for tests only
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

STORAGES = {
    **STORAGES,  # noqa: F405
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

# Ignore translations edited locally; tests that need live ones make their own.
LOCALE_PATHS = [REPO_LOCALE_DIR]  # noqa: F405
