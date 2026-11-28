import logging
from smtplib import SMTPException
from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.auth import logout, update_session_auth_hash
from django.contrib.auth.forms import PasswordChangeForm, PasswordResetForm, SetPasswordForm
from django.contrib.auth.tokens import default_token_generator
from django.db import transaction
from django.utils.decorators import method_decorator
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.debug import sensitive_post_parameters
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .models import User

logger = logging.getLogger(__name__)
RESET_EMAIL_UNAVAILABLE = "Recuperação de senha por e-mail temporariamente indisponível"


class PasswordInput(serializers.Serializer):
    current_password = serializers.CharField(trim_whitespace=False, max_length=4096, required=False, write_only=True)
    new_password = serializers.CharField(trim_whitespace=False, max_length=4096, write_only=True)
    new_password_confirmation = serializers.CharField(trim_whitespace=False, max_length=4096, write_only=True)
    uid = serializers.CharField(max_length=100, required=False, write_only=True)
    token = serializers.CharField(max_length=128, required=False, write_only=True)


def password_data(data, allowed):
    if not isinstance(data, dict) or set(data) != allowed:
        raise ValidationError({"detail": "Preencha somente os campos de senha solicitados."})
    serializer = PasswordInput(data=data)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


def save_form(form):
    if not form.is_valid():
        names = {"old_password": "current_password", "new_password1": "new_password", "new_password2": "new_password_confirmation"}
        raise ValidationError({names.get(key, key): list(values) for key, values in form.errors.items()})
    return form.save()


@method_decorator(never_cache, name="dispatch")
@method_decorator(csrf_protect, name="dispatch")
@method_decorator(sensitive_post_parameters(), name="dispatch")
class PasswordChangeView(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "password_change"

    @transaction.atomic
    def post(self, request):
        data = password_data(request.data, {"current_password", "new_password", "new_password_confirmation"})
        user = User.objects.select_for_update().get(pk=request.user.pk)
        form = PasswordChangeForm(user, {"old_password": data["current_password"], "new_password1": data["new_password"], "new_password2": data["new_password_confirmation"]})
        user = save_form(form)
        update_session_auth_hash(request, user)
        return Response({"detail": "Senha alterada. Esta sessão foi mantida; as demais precisarão entrar novamente."})


@method_decorator(never_cache, name="dispatch")
@method_decorator(csrf_protect, name="dispatch")
@method_decorator(sensitive_post_parameters(), name="dispatch")
class ResetRequestView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "password_reset"

    def get_throttles(self):
        if self.request.method in ("GET", "HEAD"):
            return []
        return super().get_throttles()

    def get(self, request):
        if not settings.PASSWORD_RESET_EMAIL_ENABLED:
            return Response({"available": False, "detail": RESET_EMAIL_UNAVAILABLE})
        return Response({"available": True})

    def post(self, request):
        if not settings.PASSWORD_RESET_EMAIL_ENABLED:
            return Response({"detail": RESET_EMAIL_UNAVAILABLE, "code": "password_reset_email_unavailable"}, status=503)
        if not isinstance(request.data, dict) or set(request.data) != {"email"}:
            raise ValidationError({"email": "Informe somente o e-mail."})
        form = PasswordResetForm(request.data)
        if not form.is_valid():
            raise ValidationError({"email": list(form.errors["email"])})
        if not settings.APP_PUBLIC_ORIGIN:
            return Response({"detail": "Não foi possível solicitar a redefinição. Tente novamente mais tarde."}, status=503)
        try:
            form.save(domain_override=urlsplit(settings.APP_PUBLIC_ORIGIN).netloc,
                      use_https=settings.APP_PUBLIC_ORIGIN.startswith("https://"),
                      email_template_name="accounts/password_reset_email.txt",
                      subject_template_name="accounts/password_reset_subject.txt",
                      extra_email_context={"app_origin": settings.APP_PUBLIC_ORIGIN},
                      from_email=settings.DEFAULT_FROM_EMAIL)
        except (SMTPException, OSError):
            logger.warning("Não foi possível processar uma mensagem de redefinição.")
        return Response({"detail": "Se houver uma conta ativa para esse e-mail, você receberá um link para redefinir a senha."})


@method_decorator(never_cache, name="dispatch")
@method_decorator(csrf_protect, name="dispatch")
@method_decorator(sensitive_post_parameters(), name="dispatch")
class ResetConfirmView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "password_confirm"

    @transaction.atomic
    def post(self, request):
        data = password_data(request.data, {"uid", "token", "new_password", "new_password_confirmation"})
        try:
            uid = force_str(urlsafe_base64_decode(data["uid"]))
            user = User.objects.select_for_update().get(pk=uid, is_active=True)
        except (ValueError, TypeError, OverflowError, UnicodeDecodeError, User.DoesNotExist):
            user = None
        if user is None or not user.has_usable_password() or not default_token_generator.check_token(user, data["token"]):
            raise ValidationError({"detail": "Link inválido ou expirado. Solicite uma nova redefinição."})
        save_form(SetPasswordForm(user, {"new_password1": data["new_password"], "new_password2": data["new_password_confirmation"]}))
        # Sem login automático; o hash invalida as outras sessões na próxima consulta.
        logout(request)
        return Response({"detail": "Senha redefinida. Entre com sua nova senha."})
