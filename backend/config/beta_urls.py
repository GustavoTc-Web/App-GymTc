from django.conf import settings
from django.http import FileResponse
from django.urls import path
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from .urls import urlpatterns as api_urls


@require_safe
@never_cache
def index(request):
    return FileResponse((settings.WHITENOISE_ROOT / "index.html").open("rb"), content_type="text/html; charset=utf-8")


urlpatterns = [path("", index, name="frontend"), *api_urls]
