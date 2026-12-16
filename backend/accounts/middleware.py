from time import time

from django.conf import settings


def renew_remembered_session(get_response):
    def middleware(request):
        response = get_response(request)
        # SessionMiddleware renova o cookie e o prazo no banco juntos.
        # Limita as escritas do polling e não renova sessões curtas ou anônimas.
        if (
            request.path.startswith("/api/")
            and 200 <= response.status_code < 300
            and request.session.accessed
            and request.user.is_authenticated
            and request.session.get_expiry_age() == settings.REMEMBER_SESSION_AGE
        ):
            now = int(time())
            if now - request.session.get("renewed_at", 0) >= 3600:
                request.session["renewed_at"] = now
        return response

    return middleware
