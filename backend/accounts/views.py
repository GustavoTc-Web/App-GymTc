from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.debug import sensitive_post_parameters
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .models import User
from .serializers import LoginSerializer, RegisterSerializer, UpdateNameSerializer, UserSerializer


def csrf_failure(request, reason=""):
    # Não expor o motivo interno (origem, cabeçalhos ou conteúdo recebido).
    response = JsonResponse(
        {"detail": "A confirmação de segurança expirou ou é inválida. Tente novamente.",
         "code": "csrf_failed"},
        status=403,
    )
    response["Cache-Control"] = "no-store"
    return response


@never_cache
@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def csrf(request):
    return Response({"csrfToken": get_token(request)})


# Aplicar csrf_protect em dispatch, antes do DRF, protege também os anônimos.
@method_decorator(never_cache, name="dispatch")
@method_decorator(sensitive_post_parameters("password", "password_confirmation"), name="dispatch")
@method_decorator(csrf_protect, name="dispatch")
class RegisterView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "register"

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                serializer.save()
        except IntegrityError:
            # A restrição do banco continua protegendo cadastros concorrentes.
            if User.objects.filter(email__iexact=serializer.validated_data["email"]).exists():
                raise ValidationError({"email": ["Já existe uma conta com este e-mail."]}) from None
            raise
        return Response({"detail": "Conta criada. Entre com seu e-mail e senha."}, status=201)


@method_decorator(never_cache, name="dispatch")
@method_decorator(sensitive_post_parameters("password"), name="dispatch")
@method_decorator(csrf_protect, name="dispatch")
class LoginView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        credentials = serializer.validated_data.copy()
        remember = credentials.pop("remember_me")
        user = authenticate(request=request, **credentials)
        if user is None:
            return Response(
                {"detail": "E-mail ou senha inválidos.", "code": "invalid_credentials"},
                status=401,
            )
        login(request, user)
        # Também redefine a duração se a mesma conta entrar novamente sem marcar.
        request.session.set_expiry(settings.REMEMBER_SESSION_AGE if remember else None)
        return Response({"user": UserSerializer(user).data})


@method_decorator(never_cache, name="dispatch")
@method_decorator(csrf_protect, name="dispatch")
class MeView(APIView):
    # IsAuthenticated e SessionAuthentication vêm da configuração global.
    def get(self, request):
        return Response({"user": UserSerializer(request.user).data})

    def patch(self, request):
        # O alvo é sempre a sessão atual; IDs e outros campos são rejeitados.
        serializer = UpdateNameSerializer(request.user, data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response({"user": UserSerializer(user).data})


@method_decorator(never_cache, name="dispatch")
@method_decorator(csrf_protect, name="dispatch")
class LogoutView(APIView):
    def post(self, request):
        logout(request)
        return Response({"detail": "Você saiu da sua conta."})
