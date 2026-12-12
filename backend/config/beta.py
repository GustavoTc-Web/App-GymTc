"""Configuração do beta HTTPS atrás do proxy de hospedagem."""

from .settings import *  # noqa: F403

if DEBUG or not APP_PUBLIC_ORIGIN:  # noqa: F405
    raise ImproperlyConfigured("O beta exige DEBUG=false e uma origem HTTPS.")  # noqa: F405

ALLOWED_HOSTS = [urlsplit(APP_PUBLIC_ORIGIN).hostname]  # noqa: F405
CSRF_TRUSTED_ORIGINS = [APP_PUBLIC_ORIGIN]  # noqa: F405
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = True
# O health check interno do provedor roda por HTTP.
SECURE_REDIRECT_EXEMPT = [r"^api/health/$"]
SECURE_HSTS_SECONDS = 86400
SECURE_HSTS_INCLUDE_SUBDOMAINS = True

MIDDLEWARE = [
    MIDDLEWARE[0],  # noqa: F405
    "whitenoise.middleware.WhiteNoiseMiddleware",
    *MIDDLEWARE[1:],  # noqa: F405
]
ROOT_URLCONF = "config.beta_urls"
WHITENOISE_ROOT = BASE_DIR / "web"  # noqa: F405

on_render = os.environ.get("RENDER") == "true"  # noqa: F405
if on_render:
    MIDDLEWARE.append("config.render_proxy.render_client_address")

storage_endpoint = os.environ.get("SUPABASE_S3_ENDPOINT")  # noqa: F405
if on_render or storage_endpoint:
    from botocore.config import Config

    endpoint = urlsplit(storage_endpoint or "")  # noqa: F405
    if not endpoint.hostname or endpoint.scheme not in {"http", "https"}:
        raise ImproperlyConfigured("Configure SUPABASE_S3_ENDPOINT com o endpoint S3 do projeto.")  # noqa: F405
    if on_render and (endpoint.scheme != "https" or not endpoint.hostname.endswith(".storage.supabase.co")):
        raise ImproperlyConfigured("No Render, use o endpoint HTTPS de Storage do Supabase.")  # noqa: F405
    STORAGES = {
        "default": {
            "BACKEND": "config.private_storage.PrivateMediaStorage",
            "OPTIONS": {
                "endpoint_url": storage_endpoint,
                "bucket_name": os.environ["SUPABASE_MEDIA_BUCKET"],  # noqa: F405
                "region_name": os.environ["SUPABASE_S3_REGION"],  # noqa: F405
                "access_key": os.environ["SUPABASE_S3_ACCESS_KEY_ID"],  # noqa: F405
                "secret_key": os.environ["SUPABASE_S3_SECRET_ACCESS_KEY"],  # noqa: F405
                "default_acl": None,
                "querystring_auth": False,
                "file_overwrite": False,
                "max_memory_size": 1024 * 1024,
                "client_config": Config(
                    signature_version="s3v4", s3={"addressing_style": "path"},
                    request_checksum_calculation="when_required", response_checksum_validation="when_required",
                    connect_timeout=5, read_timeout=15, retries={"total_max_attempts": 2},
                ),
            },
        },
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }

BREVO_API_KEY = os.environ.get("BREVO_API_KEY", "").strip()  # noqa: F405
brevo_sender = os.environ.get("DJANGO_DEFAULT_FROM_EMAIL", "").strip()  # noqa: F405
PASSWORD_RESET_EMAIL_ENABLED = bool(BREVO_API_KEY and brevo_sender)
EMAIL_BACKEND = "config.brevo.BrevoEmailBackend" if PASSWORD_RESET_EMAIL_ENABLED else "django.core.mail.backends.dummy.EmailBackend"
