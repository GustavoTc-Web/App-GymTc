"""Fotos privadas, decodificadas e regravadas sem metadados do arquivo original."""
from io import BytesIO
from pathlib import Path
import logging
import uuid
import warnings

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from PIL import Image, ImageOps, UnidentifiedImageError
from rest_framework.exceptions import ValidationError

logger = logging.getLogger(__name__)
MAX_PHOTO_BYTES = 3 * 1024 * 1024


def prepare_photo(upload):
    if Path(upload.name).suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp"):
        raise ValidationError({"photo": "Use uma imagem JPEG, PNG ou WebP."})
    if not 0 < upload.size <= MAX_PHOTO_BYTES:
        raise ValidationError({"photo": "A foto deve ter no máximo 3 MB."})
    raw = upload.read(MAX_PHOTO_BYTES + 1)
    if len(raw) > MAX_PHOTO_BYTES:
        raise ValidationError({"photo": "A foto deve ter no máximo 3 MB."})
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(raw)) as image:
                if image.format not in ("JPEG", "PNG", "WEBP") or getattr(image, "n_frames", 1) != 1:
                    raise ValueError
                if not (0 < image.width <= 4096 and 0 < image.height <= 4096):
                    raise ValueError
                image.verify()
            with Image.open(BytesIO(raw)) as image:
                image.load()
                normalized = ImageOps.exif_transpose(image).convert("RGB")
                normalized.thumbnail((512, 512))
                output = BytesIO()
                normalized.save(output, format="JPEG", quality=85)
        return ContentFile(output.getvalue(), name=f"{uuid.uuid4().hex}.jpg")
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError, EOFError, Image.DecompressionBombWarning, Image.DecompressionBombError):
        raise ValidationError({"photo": "Envie uma imagem válida, sem animação, com até 4096 × 4096 pixels."}) from None


def delete_old_photo(name):
    if name:
        try:
            default_storage.delete(name)
        except OSError:
            # O arquivo desvinculado já não pode ser entregue pela API.
            logger.warning("Não foi possível limpar uma foto desvinculada.")
