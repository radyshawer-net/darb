"""
Darb — Django settings.

Rule #1: nothing secret lives in this file. Secrets and per-machine values come from
environment variables (a local `.env` file, or the real environment on the server).
Rule #2: safe by default. If DJANGO_DEBUG is not explicitly "true", the strict
production security settings are switched on.
"""
import os
import sys
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from django.core.management.utils import get_random_secret_key
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# Real environment variables win over .env (override=False is the default).
load_dotenv(BASE_DIR / ".env")


# ---------------------------------------------------------------- env helpers
def env_str(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def env_bool(name: str, default: bool = False) -> bool:
    return env_str(name, str(default)).lower() in {"1", "true", "yes", "on"}


def env_int(name: str, default: int) -> int:
    raw = env_str(name)
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        raise ImproperlyConfigured(f"{name} must be an integer, got {raw!r}")


def env_list(name: str, default: str = "") -> list[str]:
    return [item.strip() for item in env_str(name, default).split(",") if item.strip()]


# --------------------------------------------------------------------- core
DEBUG = env_bool("DJANGO_DEBUG", False)
# True only while running `python manage.py test` (used to relax HTTPS-only settings).
TESTING = sys.argv[1:2] == ["test"]

SECRET_KEY = env_str("DJANGO_SECRET_KEY")
if not SECRET_KEY:
    if DEBUG or TESTING:
        # Random per start: nothing secret is stored in the repo. Sessions reset on restart.
        SECRET_KEY = get_random_secret_key()
    else:
        raise ImproperlyConfigured(
            "DJANGO_SECRET_KEY is not set. Put a long random value in .env "
            "(see .env.example for how to generate one)."
        )

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1" if DEBUG else "")
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",  # ArrayField + GIN index for problem tags
    # third party
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "allauth.socialaccount.providers.github",
    # Darb apps  (`analysis/` is a plain Python package, not a Django app)
    "accounts",
    "codeforces",
    "dashboard",
    "groups",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "allauth.account.middleware.AccountMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.template.context_processors.i18n",                
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

# ----------------------------------------------------------------- database
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env_str("POSTGRES_DB", "darb"),
        "USER": env_str("POSTGRES_USER", "darb"),
        "PASSWORD": env_str("POSTGRES_PASSWORD"),
        "HOST": env_str("POSTGRES_HOST", "localhost"),
        "PORT": env_str("POSTGRES_PORT", "5432"),
        "CONN_MAX_AGE": 60,
        "CONN_HEALTH_CHECKS": True,
        "OPTIONS": {"connect_timeout": 5},
    }
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Shared cache (a table in PostgreSQL) so rate-limit counters are the same for every
# Gunicorn worker. `python manage.py migrate` creates the table (accounts/migrations/0002).
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.db.DatabaseCache",
        "LOCATION": "darb_cache",
    }
}
RATELIMIT_USE_CACHE = "default"

# ------------------------------------------------------------ authentication
AUTH_USER_MODEL = "accounts.User"

AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",  # Django admin (staff passwords)
    "allauth.account.auth_backends.AuthenticationBackend",  # GitHub + email codes
]

# Students and coaches never get a password on our side:
#   * GitHub OAuth, or
#   * a one-time code sent to their email (allauth "login by code").
ACCOUNT_LOGIN_METHODS = {"email"}
ACCOUNT_SIGNUP_FIELDS = ["email*"]  # no password fields => passwordless accounts
ACCOUNT_USER_MODEL_USERNAME_FIELD = None  # our User has no username column
ACCOUNT_EMAIL_VERIFICATION = "mandatory"
ACCOUNT_EMAIL_VERIFICATION_BY_CODE_ENABLED = True
ACCOUNT_LOGIN_BY_CODE_ENABLED = True
ACCOUNT_LOGOUT_ON_GET = False
ACCOUNT_EMAIL_SUBJECT_PREFIX = "[Darb] "  # instead of the site domain
ACCOUNT_DEFAULT_HTTP_PROTOCOL = "http" if DEBUG or TESTING else "https"

SOCIALACCOUNT_AUTO_SIGNUP = True
SOCIALACCOUNT_EMAIL_AUTHENTICATION = False  # never auto-link by email: account-takeover risk
_github_id, _github_secret = env_str("GITHUB_CLIENT_ID"), env_str("GITHUB_SECRET")
SOCIALACCOUNT_PROVIDERS = {
    "github": {
        "SCOPE": ["user:email"],
        **(
            {"APPS": [{"client_id": _github_id, "secret": _github_secret, "key": ""}]}
            if _github_id and _github_secret
            else {}
        ),
    }
}

LOGIN_URL = "account_login"
LOGIN_REDIRECT_URL = "home"
LOGOUT_REDIRECT_URL = "home"

AUTH_PASSWORD_VALIDATORS = [  # only matters for staff accounts created in the admin
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# ------------------------------------------------------------------- email
if env_str("EMAIL_HOST"):
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_HOST = env_str("EMAIL_HOST")
    EMAIL_PORT = env_int("EMAIL_PORT", 587)
    EMAIL_HOST_USER = env_str("EMAIL_HOST_USER")
    EMAIL_HOST_PASSWORD = env_str("EMAIL_HOST_PASSWORD")
    EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
else:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"  # prints to terminal
DEFAULT_FROM_EMAIL = env_str("DEFAULT_FROM_EMAIL", "Darb <no-reply@localhost>")

# --------------------------------------------------- internationalisation
LANGUAGE_CODE = "ar"
TIME_ZONE = "Africa/Cairo"
USE_I18N = True
LANGUAGES = [("ar", "العربية"), ("en", "English")]
LOCALE_PATHS = [BASE_DIR / "locale"]
USE_TZ = True  # store UTC in the database, convert only when displaying

# ------------------------------------------------------------ static files
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"  # `collectstatic` target; Nginx serves it

# One-click demo login (config/dev_views.py). Local use only: needs DEBUG *and* this flag.
DEV_LOGIN_ENABLED = DEBUG and env_bool("DJANGO_DEV_LOGIN", False)

# Admin URL can be changed per environment (a tiny hardening step).
ADMIN_URL = env_str("DJANGO_ADMIN_URL", "admin/").lstrip("/")
if ADMIN_URL and not ADMIN_URL.endswith("/"):
    ADMIN_URL += "/"

# ---------------------------------------------------------------- security
if not DEBUG and not TESTING:
    SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", True)
    SESSION_COOKIE_SECURE = env_bool("DJANGO_SECURE_COOKIES", True)
    CSRF_COOKIE_SECURE = env_bool("DJANGO_SECURE_COOKIES", True)
    SECURE_HSTS_SECONDS = env_int("DJANGO_HSTS_SECONDS", 3600)
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
if env_bool("DJANGO_BEHIND_PROXY"):
    # Only enable when Nginx sets (and overwrites) X-Forwarded-Proto. Otherwise a client
    # could fake it. Without this, SECURE_SSL_REDIRECT would loop forever behind Nginx.
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"

# ------------------------------------------------------------ Codeforces
# Hard rule from Codeforces: at most one API request per two seconds.
CF_API_BASE = "https://codeforces.com/api"
CF_MIN_INTERVAL_SECONDS = float(env_str("CF_MIN_INTERVAL_SECONDS", "2"))
CF_REQUEST_TIMEOUT_SECONDS = 20

# Product rules from the project study (keep them here so they can be tuned in one place)
VERIFICATION_WINDOW_MINUTES = 5       # time allowed to submit the compile-error solution
REFRESH_COOLDOWN_MINUTES = 5          # "refresh" button: once per 5 minutes at most
INACTIVE_AFTER_DAYS = 7               # red flag: no solved problem for 7 days
RATING_CHANGE_WINDOW_DAYS = 30        # coach table: rating change over this many days
AUTO_SYNC_INTERVAL_MINUTES = 60       # worker re-syncs every known handle at least this often
PROBLEMSET_REFRESH_HOURS = 24         # problem bank is pulled once a day
SUGGESTION_SOLVED_WITHIN_HOURS = 24   # success metric: a suggested problem counts if solved within this many hours

if TESTING:
    PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]  # faster tests
    EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

# -------------------------------------------------------------------- logging
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"plain": {"format": "%(asctime)s %(levelname)s %(name)s: %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "plain"}},
    "root": {"handlers": ["console"], "level": env_str("DJANGO_LOG_LEVEL", "CRITICAL" if TESTING else "INFO")},
}
if TESTING:
    # The tests provoke 400/403/404/429/503 answers and Codeforces failures on purpose;
    # keep those log lines out of the test output (assertLogs still sees them).
    LOGGING["loggers"] = {"django.request": {"level": "CRITICAL"}, "django.security": {"level": "CRITICAL"}}


# ------------------------------------------------------------ AI (optional)
# OpenAI-compatible API, called from the server only. Empty key = the AI buttons are hidden.
AI_API_KEY = env_str("AI_API_KEY")
AI_BASE_URL = env_str("AI_BASE_URL", "https://abliterator.ai/v1")
AI_MODEL = env_str("AI_MODEL", "deepseek-v4.1-flash-abliterated")
AI_TIMEOUT = env_int("AI_TIMEOUT", 45)
