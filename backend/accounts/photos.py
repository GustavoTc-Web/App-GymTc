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


def prepare_photo(upload, crop=None, *, max_bytes=MAX_PHOTO_BYTES, max_edge=512):
    if Path(upload.name).suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp"):
        raise ValidationError({"photo": "Use uma imagem JPEG, PNG ou WebP."})
    size_error = {"photo": f"A foto deve ter no máximo {max_bytes // (1024 * 1024)} MB."}
    if not 0 < upload.size <= max_bytes:
        raise ValidationError(size_error)
    raw = upload.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise ValidationError(size_error)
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
                oriented = ImageOps.exif_transpose(image)
                normalized = oriented.convert("RGB")
                if crop is not None:
                    # Transparência usa o fundo da prévia, sem depender de RGB oculto.
                    rgba = oriented.convert("RGBA")
                    normalized = Image.new("RGB", oriented.size, (15, 23, 42))
                    normalized.paste(rgba, mask=rgba.getchannel("A"))
                    # Coordenadas inteiras na imagem já orientada, iguais às da prévia.
                    x, y, size = crop["crop_x"], crop["crop_y"], crop["crop_size"]
                    width, height = normalized.size
                    if not ((min(width, height) + 3) // 4 <= size <= min(width, height)
                            and 0 <= x <= width - size and 0 <= y <= height - size):
                        raise ValidationError({"photo": "O enquadramento deve ficar dentro da imagem, com zoom de até 4 vezes."})
                    normalized = normalized.crop((x, y, x + size, y + size))
                normalized.thumbnail((max_edge, max_edge))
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
