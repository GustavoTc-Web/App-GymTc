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
