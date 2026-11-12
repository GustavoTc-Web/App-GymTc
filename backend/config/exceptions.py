import logging

from rest_framework.exceptions import MethodNotAllowed, NotAuthenticated, ParseError, Throttled, UnsupportedMediaType
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger(__name__)


def api_exception_handler(exc, context):
    """Erros esperados do DRF; nunca devolver detalhes de falhas internas."""
    response = exception_handler(exc, context)
    if response is None:
        # Não registrar corpo, credenciais, variáveis locais ou mensagem da exceção.
        logger.error("Falha interna ao processar uma solicitação da API.")
        return Response(
            {"detail": "Não foi possível concluir a solicitação. Tente novamente mais tarde.",
             "code": "server_error"},
            status=500,
        )
    if isinstance(exc, NotAuthenticated):
        response.data = {"detail": "Entre na sua conta para continuar.", "code": "not_authenticated"}
    elif isinstance(exc, Throttled):
        response.data = {
            "detail": "Muitas tentativas. Aguarde antes de tentar novamente.",
            "code": "throttled",
        }
    elif isinstance(exc, ParseError):
        response.data = {"detail": "Envie um JSON válido.", "code": "parse_error"}
    elif isinstance(exc, UnsupportedMediaType):
        response.data = {"detail": "Envie os dados no formato JSON.", "code": "unsupported_media_type"}
    elif isinstance(exc, MethodNotAllowed):
        response.data = {"detail": "Método não permitido.", "code": "method_not_allowed"}
    return response
