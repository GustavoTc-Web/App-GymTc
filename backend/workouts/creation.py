import hashlib
import json
from uuid import UUID

from django.contrib.auth import get_user_model
from rest_framework.exceptions import APIException, ValidationError


class CreationConflict(APIException):
    status_code = 409
    default_detail = "O envio anterior já foi salvo. Abra o registro na lista para editar seus dados."
    default_code = "creation_conflict"


def prepare_creation(request, model):
    """Confere reenvios enquanto a view mantém a transação aberta."""
    header = request.headers.get("Idempotency-Key")
    if header is None:
        return {}, None
    try:
        key = UUID(header)
    except ValueError:
        raise ValidationError("A chave de envio é inválida.") from None

    # O usuário é um bloqueio estável mesmo antes de existir um registro.
    get_user_model().objects.select_for_update().get(pk=request.user.pk)
    digest = hashlib.sha256(json.dumps(request.data, sort_keys=True).encode()).hexdigest()
    previous = model.objects.filter(owner=request.user, creation_key=key).first()
    if previous is not None and previous.creation_hash != digest:
        raise CreationConflict()
    return {"creation_key": key, "creation_hash": digest}, previous
