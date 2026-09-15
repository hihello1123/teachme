import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

TEACHME_ENV = os.environ.get("TEACHME_ENV", "development").lower()
if TEACHME_ENV not in {"development", "production"}:
    raise ImproperlyConfigured("TEACHME_ENV must be either 'development' or 'production'.")

IS_PRODUCTION = TEACHME_ENV == "production"
DEFAULT_DEV_SECRET_KEY = "django-insecure-teachme-dev-key"
MIN_PRODUCTION_SECRET_KEY_LENGTH = 50
MIN_PRODUCTION_SECRET_KEY_UNIQUE_CHARACTERS = 8
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", DEFAULT_DEV_SECRET_KEY)
DEBUG_VALUE = os.environ.get("DEBUG", "True")
DEBUG = DEBUG_VALUE.lower() == "true"


def env_list(name, default=""):
    return [value.strip() for value in os.environ.get(name, default).split(",") if value.strip()]


ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", "" if IS_PRODUCTION else "127.0.0.1,localhost")
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS")

if IS_PRODUCTION:
    if (
        not SECRET_KEY
        or SECRET_KEY in {DEFAULT_DEV_SECRET_KEY, "change-me"}
        or SECRET_KEY.startswith("django-insecure-")
        or len(SECRET_KEY) < MIN_PRODUCTION_SECRET_KEY_LENGTH
        or len(set(SECRET_KEY)) < MIN_PRODUCTION_SECRET_KEY_UNIQUE_CHARACTERS
    ):
        raise ImproperlyConfigured(
            "TEACHME_ENV=production requires a non-default, non-insecure DJANGO_SECRET_KEY "
            "with at least 50 characters and 8 unique characters."
        )
    if DEBUG_VALUE.lower() != "false":
        raise ImproperlyConfigured("TEACHME_ENV=production requires DEBUG=False.")
    if not ALLOWED_HOSTS:
        raise ImproperlyConfigured("TEACHME_ENV=production requires a nonempty ALLOWED_HOSTS.")
    if "*" in ALLOWED_HOSTS:
        raise ImproperlyConfigured("TEACHME_ENV=production does not permit ALLOWED_HOSTS='*'.")
    if not CSRF_TRUSTED_ORIGINS:
        raise ImproperlyConfigured("TEACHME_ENV=production requires a nonempty CSRF_TRUSTED_ORIGINS.")

    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_SSL_REDIRECT = True
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_HSTS_SECONDS = 31_536_000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True

INSTALLED_APPS = [
    "daphne",
    "channels",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django_q",
    "learning",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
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
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

AUTH_PASSWORD_VALIDATORS = []
LANGUAGE_CODE = "ko-kr"
TIME_ZONE = "Asia/Seoul"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LLM_PROVIDER = os.environ.get("LLM_PROVIDER", "mock")
OLLAMA_BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "gemma3:4b")
OLLAMA_EMBEDDING_MODEL = os.environ.get("OLLAMA_EMBEDDING_MODEL", "nomic-embed-text")
LECTURE_NOTES_DIR = BASE_DIR / "data" / "lecture_notes"
CHANNEL_LAYERS = {"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}}
EMAIL_BACKEND = os.environ.get("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
EMAIL_HOST = os.environ.get("EMAIL_HOST", "")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = os.environ.get("EMAIL_USE_TLS", "True").lower() == "true"
EMAIL_TIMEOUT = int(os.environ.get("EMAIL_TIMEOUT", "10"))
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "TeachMe <noreply@teachme.local>")
MAX_USER_MATERIAL_SIZE = 15 * 1024 * 1024
MAX_USER_MATERIAL_FILES_PER_UPLOAD = 3
MAX_USER_MATERIAL_TOTAL_UPLOAD_SIZE = 30 * 1024 * 1024
MAX_USER_MATERIAL_TOTAL_STORAGE = 100 * 1024 * 1024
MAX_USER_MATERIAL_PAGES = 100
MAX_USER_MATERIAL_PAGE_TEXT_CHARACTERS = 20_000
MAX_USER_MATERIAL_TOTAL_TEXT_CHARACTERS = 200_000
Q_CLUSTER = {
    "name": "teachme",
    "orm": "default",
    "workers": 1,
    "timeout": 120,
    "retry": 180,
    "queue_limit": 10,
    "save_limit": 250,
}
