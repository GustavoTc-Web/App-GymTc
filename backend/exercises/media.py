"""Closed media formats/providers; never fetch remote URLs on the server."""

import re
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

from django.core.exceptions import ValidationError


FILE_TYPES = {".gif": "image/gif", ".mp4": "video/mp4", ".webm": "video/webm"}


def demonstration_upload_to(instance, filename):
    # Independent from user-controlled paths and exercise names.
    return f"demonstrations/{uuid4().hex}{Path(filename).suffix.lower()}"


def validate_demonstration_file(value):
    suffix = Path(value.name).suffix.lower()
    if suffix not in FILE_TYPES:
        raise ValidationError("Envie GIF, MP4 ou WebM.")
    limit = (8 if suffix == ".gif" else 20) * 1024 * 1024
    try:
        size = value.size
    except OSError:
        raise ValidationError("O arquivo não está disponível. Limpe ou envie novamente.")
    if not 0 < size <= limit:
        raise ValidationError(f"O arquivo deve ter até {limit // (1024 * 1024)} MiB e não pode estar vazio.")
    try:
        declared = getattr(value, "content_type", None) or getattr(value.file, "content_type", None)
        if declared and declared != FILE_TYPES[suffix]:
            raise ValidationError("O tipo informado não corresponde à extensão do arquivo.")
        position = value.tell()
        try:
            value.seek(0)
            header = value.read(64)
        finally:
            value.seek(position)
    except OSError:
        raise ValidationError("O arquivo não está disponível. Limpe ou envie novamente.")
    valid = (
        suffix == ".gif" and header[:6] in (b"GIF87a", b"GIF89a") and len(header) >= 13
        or suffix == ".mp4" and len(header) >= 16 and header[4:8] == b"ftyp"
        and header[8:12] in (b"isom", b"iso2", b"mp41", b"mp42", b"avc1", b"M4V ")
        or suffix == ".webm" and header[:4] == b"\x1aE\xdf\xa3" and b"webm" in header.lower()
    )
    if not valid:
        raise ValidationError("O conteúdo não tem a assinatura do formato selecionado.")


def supported_video(value):
    """Only direct Commons videos: native controls and keyboard stay in our modal."""
    try:
        url = urlsplit(value)
        if (url.scheme == "https" and url.hostname == "upload.wikimedia.org"
                and not (url.username or url.password or url.port or url.query or url.fragment)
                and not any(char.isspace() for char in value)
                and re.fullmatch(r"/wikipedia/commons/[0-9a-f]/[0-9a-f]{2}/[^/]+\.(?:mp4|webm)", url.path)):
            return {"url": f"https://upload.wikimedia.org{url.path}"}
    except (ValueError, TypeError):
        pass
    raise ValidationError(
        "Use um link HTTPS direto de vídeo MP4/WebM do Wikimedia Commons (upload.wikimedia.org). "
        "Páginas de vídeo, YouTube, Vimeo e HTML de incorporação não são suportados."
    )


def validate_demonstration_url(value):
    supported_video(value)
