from pathlib import Path

import django.conf.locale
from django.utils.csp import CSP
from environs import Env


PROJECT_DIR = Path(__file__).parent.parent
BASE_DIR = PROJECT_DIR.parent

env = Env(prefix="KMSTCA_")
env.read_env()


# Security and CSRF
SECRET_KEY = env("SECRET_KEY")
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS")
CSRF_TRUSTED_ORIGINS = env.list("CSRF_ORIGINS")


# Application definition
INSTALLED_APPS = [
    "kmstca",
    "home",
    "search",
    "news",
    "infodesk",
    "citizenship",
    "govadmin",
    "translations",  # before rosetta, to override its templates
    "rosetta",
    "wagtail.contrib.forms",
    "wagtail.contrib.redirects",
    "wagtail.contrib.settings",
    "wagtail.embeds",
    "wagtail.sites",
    "wagtail.users",
    "wagtail.snippets",
    "wagtail.documents",
    "wagtail.images",
    "wagtail.search",
    "wagtail.admin",
    "wagtail",
    "modelcluster",
    "taggit",
    "django_filters",
    # SimpleAdminConfig: no autodiscovery onto Django's default admin site, which
    # is deliberately not routed. The government portal is its own AdminSite.
    "django.contrib.admin.apps.SimpleAdminConfig",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    "django_minify_html",
]

MIDDLEWARE = [
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "kmstca.middleware.AdminPortalGuardMiddleware",
    "kmstca.middleware.AdminLanguageMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.csp.ContentSecurityPolicyMiddleware",
    "kmstca.middleware.WebsiteMinifyHtmlMiddleware",
    "wagtail.contrib.redirects.middleware.RedirectMiddleware",
]

ROOT_URLCONF = "kmstca.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "wagtail.contrib.settings.context_processors.settings",
            ],
            # {% text %}, needed in nearly every template
            "builtins": ["kmstca.templatetags.oderian"],
        },
    },
]

WSGI_APPLICATION = "kmstca.wsgi.application"


# Database
# https://docs.djangoproject.com/en/5.2/ref/settings/#databases

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("POSTGRES_NAME"),
        "USER": env("POSTGRES_USER"),
        "PASSWORD": env("POSTGRES_PASSWORD"),
        "HOST": env("POSTGRES_HOST"),
        "PORT": env("POSTGRES_PORT"),
        "CONN_HEALTH_CHECKS": True,
        "OPTIONS": {
            "pool": {
                "min_size": 2,
                "max_size": 6,
                "timeout": 10,
            },
        },
    }
}


# Default auto field
# https://docs.djangoproject.com/en/5.2/ref/settings/#default-auto-field

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# Password validation
# https://docs.djangoproject.com/en/5.2/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"  # noqa: E501
    },
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]


# User model
# https://docs.wagtail.org/en/stable/advanced_topics/customization/custom_user_models.html

AUTH_USER_MODEL = "kmstca.User"

# Username/password login with failed-attempt limits, used by every login page.
AUTHENTICATION_BACKENDS = ["kmstca.auth.ThrottledModelBackend"]

# Public sign-in is Mēn Samitis. The CMS and government admin portals each have
# their own login pages under their own paths.
LOGIN_URL = "citizenship:login"
LOGIN_REDIRECT_URL = "citizenship:dashboard"
WAGTAILADMIN_LOGIN_URL = "wagtailadmin_login"


# Admin portal paths (no leading or trailing slash). Override per deployment.
CMS_ADMIN_PATH = env.str("CMS_ADMIN_PATH", "cms-admin").strip("/")
GOV_ADMIN_PATH = env.str("GOV_ADMIN_PATH", "gov-admin").strip("/")


# Citizenship
CITIZENSHIP_REGISTRATION_CODE_VALID_DAYS = env.int(
    "REGISTRATION_CODE_VALID_DAYS", 90
)

# request.META key holding the client IP when behind a trusted reverse proxy,
# e.g. "HTTP_X_FORWARDED_FOR". Leave unset when not behind a proxy, since the
# header can otherwise be spoofed by clients.
CLIENT_IP_HEADER = env.str("CLIENT_IP_HEADER", None)


# Sessions and cookies
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 60 * 60 * 8
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
CSRF_FAILURE_VIEW = "kmstca.views.csrf_failure"

# Content Security Policy, in REPORT-ONLY mode: browsers log violations to the
# console but block nothing. Browse the public site, both admin portals, the
# Wagtail page editor (including previews and embeds) and Mēn Samitis with the
# console open; add any legitimate sources that show up, then switch to
# enforcing by renaming SECURE_CSP_REPORT_ONLY to SECURE_CSP.
SECURE_CSP_REPORT_ONLY = {
    "default-src": [CSP.SELF],
    "script-src": [CSP.SELF],
    # Wagtail's admin and some templates use inline style attributes.
    "style-src": [
        CSP.SELF,
        CSP.UNSAFE_INLINE,
        "https://fonts.googleapis.com",
        "https://cdn.boxicons.com",
    ],
    "font-src": [CSP.SELF, "data:", "https://fonts.gstatic.com", "https://cdn.boxicons.com"],
    "img-src": [CSP.SELF, "data:", "blob:"],
    "media-src": [CSP.SELF],
    "frame-src": [CSP.SELF, "https:"],  # Wagtail embeds (video providers etc.)
    "connect-src": [CSP.SELF],
    "object-src": [CSP.NONE],
    "base-uri": [CSP.SELF],
    "form-action": [CSP.SELF],
    "frame-ancestors": [CSP.SELF],  # Wagtail's preview panel frames the site
}


# Internationalization
# https://docs.djangoproject.com/en/5.2/topics/i18n/

# The public site is in Oderian. Its text, including translations of Django's
# built-in messages, lives in locale/ (compiled to .mo
# by `make messages`; Django refuses to start without a compiled catalogue for
# LANGUAGE_CODE). The admin portals are always served in English, see
# kmstca.middleware.AdminLanguageMiddleware.
LANGUAGE_CODE = "x-wadgaris"
LANGUAGES = [("x-wadgaris", "Oderian")]
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

# Teach Django about the language so get_language_info() works for it.
django.conf.locale.LANG_INFO = {
    **django.conf.locale.LANG_INFO,
    "x-wadgaris": {
        "bidi": False,
        "code": "x-wadgaris",
        "name": "Oderian",
        "name_local": "Oderian",
    },
}

# The site's own text and Oderian translations of Django's built-in messages.
#
# Do not run `makemessages`: it can't see the keys used by kmstca.text, and comments
# out every entry it can't find in this project's code. Add new keys to the .po file
# by hand; the tests check that it matches the keys in use.
#
# Staff edit translations on the live site, under "Translations" in the CMS. The
# editor (django-rosetta) works on a copy in LIVE_LOCALE_DIR, a persistent volume
# in production, which translations.merge updates from locale/ on every start.
# Whatever has no translation there falls back to locale/.
REPO_LOCALE_DIR = BASE_DIR / "locale"
LIVE_LOCALE_DIR = BASE_DIR / "var" / "locale"
LOCALE_PATHS = [LIVE_LOCALE_DIR, REPO_LOCALE_DIR]

ROSETTA_ACCESS_CONTROL_FUNCTION = "kmstca.access.can_edit_translations"
ROSETTA_EXCLUDED_PATHS = [str(REPO_LOCALE_DIR)]
ROSETTA_MESSAGES_PER_PAGE = 25

# Wagtail page content is in Oderian; the Wagtail admin UI stays in English.
WAGTAIL_CONTENT_LANGUAGES = LANGUAGES
WAGTAILADMIN_PERMITTED_LANGUAGES = [("en", "English")]


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/5.2/howto/static-files/

STATICFILES_FINDERS = [
    "django.contrib.staticfiles.finders.FileSystemFinder",
    "django.contrib.staticfiles.finders.AppDirectoriesFinder",
]

STATICFILES_DIRS = [PROJECT_DIR / "static"]

STATIC_ROOT = BASE_DIR / "static"
STATIC_URL = env("STATIC_URL")


# Storage
# https://docs.djangoproject.com/en/5.2/ref/settings/#std-setting-STORAGES
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.ManifestStaticFilesStorage"
    },
}

# Django sets a maximum of 1000 fields per form by default, but particularly complex
# page models can exceed this limit within Wagtail's page editor.
DATA_UPLOAD_MAX_NUMBER_FIELDS = 10_000


# Wagtail settings

WAGTAIL_SITE_NAME = "kmst.ca"

# Search
# https://docs.wagtail.org/en/stable/topics/search/backends.html
WAGTAILSEARCH_BACKENDS = {"default": {"BACKEND": "wagtail.search.backends.database"}}

# Base URL to use when referring to full URLs within the Wagtail admin backend -
# e.g. in notification emails. Don't include '/admin' or a trailing slash
WAGTAILADMIN_BASE_URL = env("BASE_URL")

# Allowed file extensions for documents in the document library.
# This can be omitted to allow all files, but note that this may present a security risk
# if untrusted users are allowed to upload files -
# see https://docs.wagtail.org/en/stable/advanced_topics/deploying.html#user-uploaded-files
WAGTAILDOCS_EXTENSIONS = [
    "csv",
    "docx",
    "key",
    "odt",
    "pdf",
    "pptx",
    "rtf",
    "txt",
    "xlsx",
    "zip",
]
