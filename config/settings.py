"""Ijtimoiy faollik indeksi platformasi — Django sozlamalari.

Barcha maxfiy va muhitga bog'liq qiymatlar .env faylidan (yoki muhit
o'zgaruvchilaridan) o'qiladi. Namuna: .env.example
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

try:  # .env fayl bo'lsa yuklaymiz (ixtiyoriy)
    from dotenv import load_dotenv

    load_dotenv(BASE_DIR / ".env")
except ImportError:  # pragma: no cover
    pass


def env(name, default=None):
    return os.environ.get(name, default)


def env_bool(name, default=False):
    val = os.environ.get(name)
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "on"}


def env_list(name, default=""):
    return [x.strip() for x in env(name, default).split(",") if x.strip()]


SECRET_KEY = env("DJANGO_SECRET_KEY", "dev-only-insecure-key-change-me")
DEBUG = env_bool("DJANGO_DEBUG", True)
if not DEBUG and SECRET_KEY.startswith("dev-only"):
    from django.core.exceptions import ImproperlyConfigured

    raise ImproperlyConfigured("Serverda DJANGO_SECRET_KEY ni .env faylida o‘rnating (DEPLOY_AHOST.md ga qarang).")
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS", "")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "accounts",
    "tg",
    "reports",
    "stats",
    "review",
    "control",
    "core",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "accounts.middleware.ForcePasswordChangeMiddleware",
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
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.context_processors.site",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# Ma'lumotlar bazasi: DATABASE_URL berilmasa SQLite ishlatiladi.
# PostgreSQL uchun: DB_ENGINE=postgres va DB_* o'zgaruvchilari.
if env("DB_ENGINE") == "postgres":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": env("DB_NAME", "faollik"),
            "USER": env("DB_USER", "postgres"),
            "PASSWORD": env("DB_PASSWORD", ""),
            "HOST": env("DB_HOST", "localhost"),
            "PORT": env("DB_PORT", "5432"),
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": env("SQLITE_PATH", str(BASE_DIR / "db.sqlite3")),
        }
    }

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 6}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
]

LANGUAGE_CODE = "uz"
TIME_ZONE = "Asia/Tashkent"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    # Manifestsiz saqlash: collectstatic unutilsa ham sayt "500" bermaydi
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}
# CSS/JS'ni collectstatic'siz ham to'g'ridan-to'g'ri ilova papkalaridan berish (oddiy hostinglar uchun qulay)
WHITENOISE_USE_FINDERS = True

MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"
SERVE_MEDIA = env_bool("SERVE_MEDIA", True)

DATA_UPLOAD_MAX_MEMORY_SIZE = 60 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "core:dashboard"
LOGOUT_REDIRECT_URL = "core:home"

# --- Telegram -------------------------------------------------------------
TELEGRAM_BOT_TOKEN = env("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_BOT_USERNAME = env("TELEGRAM_BOT_USERNAME", "").lstrip("@")
# Webhook manzilini taxmin qilib bo'lmasligi uchun maxfiy qism
TELEGRAM_WEBHOOK_SECRET = env("TELEGRAM_WEBHOOK_SECRET", "change-me-webhook-secret")
# Platforma obunani necha soniyada bir qayta tekshiradi
TELEGRAM_RECHECK_SECONDS = int(env("TELEGRAM_RECHECK_SECONDS", "60"))
# Bot rejimi: auto — SITE_URL https bo'lsa webhook (bot sayt ichida ishlaydi), aks holda
# `python manage.py runbot` bilan polling; webhook — doim webhook; polling — hech qachon webhook o'rnatilmaydi
TELEGRAM_MODE = env("TELEGRAM_MODE", "auto")
# Platformaning ochiq manzili (bot xabarlaridagi tugmalar va webhook uchun)
SITE_URL = env("SITE_URL", "http://127.0.0.1:8000").rstrip("/")

# --- Hujjat --------------------------------------------------------------
REPORT_MAX_IMAGES = 6
REPORT_MAX_SUMMARY_WORDS = 200
REPORT_MAX_IMAGE_MB = 10
# PDF uchun LibreOffice buyrug'i
SOFFICE_BIN = env("SOFFICE_BIN", "soffice")
# PDF dvigateli: auto (LibreOffice bo'lsa u, bo'lmasa sof Python), libreoffice, reportlab
PDF_ENGINE = env("PDF_ENGINE", "auto")

SITE_NAME = env("SITE_NAME", "IjtimoiyFaollik.uz")

# --- Terminalsiz hostinglar uchun: sayt ishga tushganda avtomatik sozlash (config/bootstrap.py)
AUTO_MIGRATE = env_bool("AUTO_MIGRATE", False)
ADMIN_USERNAME = env("ADMIN_USERNAME", "")
ADMIN_PASSWORD = env("ADMIN_PASSWORD", "")

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = env_bool("SECURE_COOKIES", True)
    CSRF_COOKIE_SECURE = env_bool("SECURE_COOKIES", True)

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}
