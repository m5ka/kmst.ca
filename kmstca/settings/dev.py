from .base import *  # noqa: F403

DEBUG = env.bool("DEBUG", default=True)  # noqa: F405

EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

MEDIA_ROOT = BASE_DIR / "media"
MEDIA_URL = "/media/"

# Plain static storage, so `runserver --insecure` can serve assets with DEBUG off
# (the manifest storage in base needs collectstatic and hashed filenames)
STORAGES = {
    **STORAGES,  # noqa: F405
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
