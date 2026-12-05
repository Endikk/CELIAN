"""Settings of the BENCH-018 Django prototype.

Database and cache settings come from the environment and the files of the
Secrets db-auth and cache-auth, as in the golden repo. A missing value is left
empty instead of stopping the import: makemigrations runs at build time without
them, and at run time the readiness check reports the database in error.
"""

import os
import secrets
from pathlib import Path


def _env(key: str) -> str:
    return os.environ.get(key, "").strip()


def _secret_file(path: str) -> str:
    file = Path(path)
    return file.read_text(encoding="utf-8").rstrip("\r\n") if file.is_file() else ""


DEBUG = False
# Drawn at each start: the API signs nothing (no session, no CSRF, no
# password reset), and no key is written in the repository.
SECRET_KEY = secrets.token_urlsafe(50)
# The kubelet probes call the pod by its IP: the host is not a control here.
ALLOWED_HOSTS = ["*"]
INSTALLED_APPS = ["notes_api"]
MIDDLEWARE: list[str] = []
ROOT_URLCONF = "notes_api.urls"
WSGI_APPLICATION = "notes_api.wsgi.application"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
USE_TZ = True
TIME_ZONE = "UTC"
USE_I18N = False
DATA_UPLOAD_MAX_MEMORY_SIZE = 16 * 1024

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "HOST": _env("DATABASE_HOST"),
        "PORT": _env("DATABASE_PORT"),
        "NAME": _env("DATABASE_NAME"),
        "USER": _secret_file("/run/secrets/db-auth/username"),
        "PASSWORD": _secret_file("/run/secrets/db-auth/password"),
        "CONN_MAX_AGE": 600,
        "CONN_HEALTH_CHECKS": True,
        "OPTIONS": {"sslmode": "disable", "connect_timeout": 2, "application_name": "bench-018-django"},
    }
}

CACHE_HOST = _env("CACHE_HOST")
CACHE_PORT = int(_env("CACHE_PORT") or "6379")
CACHE_PASSWORD = _secret_file("/run/secrets/cache-auth/password")

AUTH_ISSUER = _env("AUTH_ISSUER")
AUTH_AUDIENCE = _env("AUTH_AUDIENCE")
AUTH_PUBLIC_KEY_FILE = _env("AUTH_PUBLIC_KEY_FILE")

# Warnings and errors on stderr: with DEBUG off, Django alone would send them
# to mail_admins, which has no address here.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {"django": {"handlers": ["console"], "level": "WARNING", "propagate": False}},
}
