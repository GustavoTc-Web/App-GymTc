"""Configuração explícita do ambiente; o Compose fornece as variáveis."""

import os
from pathlib import Path
from urllib.parse import unquote, urlsplit

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]
DEBUG = os.environ.get("DJANGO_DEBUG", "false").lower() == "true"
# Opt-in local. A política de mídia também exige DEBUG; não publica rascunhos em produção.
ALLOW_PENDING_DEMONSTRATIONS = os.environ.get("DJANGO_ALLOW_PENDING_DEMONSTRATIONS", "false").lower() == "true"
render_hostname = os.environ.get("RENDER_EXTERNAL_HOSTNAME")
APP_PUBLIC_ORIGIN = os.environ.get("APP_PUBLIC_ORIGIN", f"https://{render_hostname}" if render_hostname else "").rstrip("/")
if APP_PUBLIC_ORIGIN:
    origin = urlsplit(APP_PUBLIC_ORIGIN)
    if origin.scheme not in ("http", "https") or not origin.netloc or origin.path or origin.query or origin.fragment or origin.username or origin.password:
        raise ImproperlyConfigured("APP_PUBLIC_ORIGIN deve conter somente esquema, host e porta opcional.")
    if not DEBUG and origin.scheme != "https":
        raise ImproperlyConfigured("APP_PUBLIC_ORIGIN exige HTTPS fora do desenvolvimento.")
if not SECRET_KEY or SECRET_KEY == "SUBSTITUA_POR_UMA_CHAVE_ALEATORIA":
    raise ImproperlyConfigured("Defina DJANGO_SECRET_KEY no ambiente.")

ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
    if host.strip()
]
CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",")
    if origin.strip()
]

# Cookies restritos ao host atual. Em produção (DEBUG=false), exigem HTTPS.
SESSION_ENGINE = "django.contrib.sessions.backends.db"
PASSWORD_RESET_TIMEOUT = 60 * 60
PASSWORD_RESET_EMAIL_ENABLED = True
EMAIL_BACKEND = os.environ.get("DJANGO_EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend" if DEBUG else "django.core.mail.backends.smtp.EmailBackend")
DEFAULT_FROM_EMAIL = os.environ.get("DJANGO_DEFAULT_FROM_EMAIL", "Iron Book <no-reply@localhost>")
EMAIL_HOST = os.environ.get("DJANGO_EMAIL_HOST", "localhost")
EMAIL_PORT = int(os.environ.get("DJANGO_EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.environ.get("DJANGO_EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("DJANGO_EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = os.environ.get("DJANGO_EMAIL_USE_TLS", "true").lower() == "true"
EMAIL_USE_SSL = os.environ.get("DJANGO_EMAIL_USE_SSL", "false").lower() == "true"
if EMAIL_BACKEND == "django.core.mail.backends.smtp.EmailBackend" and EMAIL_USE_TLS and EMAIL_USE_SSL:
    raise ImproperlyConfigured("No SMTP, escolha STARTTLS ou SSL implícito, não ambos.")
EMAIL_TIMEOUT = 10
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SECURE = not DEBUG
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 60 * 60 * 8
REMEMBER_SESSION_AGE = 60 * 60 * 24 * 30
CSRF_COOKIE_HTTPONLY = True  # O React obtém o token mascarado pelo endpoint CSRF.
CSRF_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_FAILURE_VIEW = "accounts.views.csrf_failure"

# Limitação básica por processo; não substitui proteção na infraestrutura.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "gymtc-local",
    }
}

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "accounts.apps.AccountsConfig",
    "exercises.apps.ExercisesConfig",
    "workouts.apps.WorkoutsConfig",
    "challenges.apps.ChallengesConfig",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "accounts.middleware.renew_remembered_session",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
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

database_url = os.environ.get("DATABASE_URL")
if database_url:
    try:
        connection = urlsplit(database_url)
        if connection.scheme not in {"postgresql", "postgres"} or not (connection.hostname and connection.username and connection.password and connection.path[1:]):
            raise ValueError
        database = {
            "NAME": unquote(connection.path[1:]),
            "USER": unquote(connection.username),
            "PASSWORD": unquote(connection.password),
            "HOST": connection.hostname,
            "PORT": connection.port or 5432,
            "OPTIONS": {"connect_timeout": 5, "sslmode": os.environ.get("POSTGRES_SSLMODE", "require")},
        }
    except ValueError:
        raise ImproperlyConfigured("Configure a URL PostgreSQL interna do serviço de hospedagem.") from None
else:
    database = {
        "NAME": os.environ["POSTGRES_DB"],
        "USER": os.environ["POSTGRES_USER"],
        "PASSWORD": os.environ["POSTGRES_PASSWORD"],
        "HOST": os.environ.get("POSTGRES_HOST", "db"),
        "PORT": os.environ.get("POSTGRES_PORT", "5432"),
        "OPTIONS": {"connect_timeout": 5},
    }
DATABASES = {"default": {"ENGINE": "django.db.backends.postgresql", **database}}

# Este valor deve existir antes da primeira migração de auth/admin.
AUTH_USER_MODEL = "accounts.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Endpoints privados exigem sessão. As exceções públicas são explícitas nas views.
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "EXCEPTION_HANDLER": "config.exceptions.api_exception_handler",
    "DEFAULT_THROTTLE_RATES": {"login": "10/min", "register": "5/hour", "group_invites": "60/hour", "password_change": "10/hour", "password_reset": "5/hour", "password_confirm": "10/hour", "profile_photo": "30/hour"},
    # Não confiar em X-Forwarded-For enviado pelo cliente. Ver docs de produção.
    "NUM_PROXIES": 0,
}

LANGUAGE_CODE = "pt-br"
TIME_ZONE = "America/Sao_Paulo"
USE_I18N = True
USE_TZ = True
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_ROOT = Path(os.environ.get("DJANGO_MEDIA_ROOT", BASE_DIR / "media"))
# Uploaded media is served only by authenticated API endpoints, never by static().
FILE_UPLOAD_MAX_MEMORY_SIZE = 1024 * 1024
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
