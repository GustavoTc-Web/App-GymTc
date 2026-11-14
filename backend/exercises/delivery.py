"""Entrega compartilhada: a API e o Admin verificam acesso antes de chamar."""
import re
from pathlib import Path

from django.core.exceptions import ValidationError
from django.http import FileResponse, Http404, HttpResponse, StreamingHttpResponse

from .media import FILE_TYPES, supported_video


def demonstration_details(exercise, file_url):
    result = {
        "name": exercise.name,
        "source": exercise.media_source,
        "license": exercise.media_license,
        "description": exercise.execution_description,
    }
    if exercise.demonstration_file:
        suffix = Path(exercise.demonstration_file.name).suffix.lower()
        if suffix not in FILE_TYPES:
            raise Http404("Formato de demonstração indisponível.")
        result.update(kind="gif" if suffix == ".gif" else "video", url=file_url)
    else:
        try:
            result.update(kind="video", **supported_video(exercise.demonstration_url))
        except ValidationError:
            raise Http404("O link da demonstração não está disponível.") from None
    return result


def file_chunks(stream, remaining):
    try:
        while remaining > 0:
            chunk = stream.read(min(64 * 1024, remaining))
            if not chunk:
                break
            remaining -= len(chunk)
            yield chunk
    finally:
        stream.close()


def demonstration_file_response(request, exercise):
    """Preserva MIME, intervalos de bytes e fechamento do arquivo em ambas as rotas."""
    field = exercise.demonstration_file
    suffix = Path(field.name).suffix.lower() if field else ""
    if suffix not in FILE_TYPES:
        raise Http404("Demonstração indisponível.")
    try:
        size = field.size
        stream = field.open("rb")
    except OSError:
        raise Http404("O arquivo de demonstração não foi encontrado.") from None
    range_header = request.headers.get("Range")
    if range_header:
        match = re.fullmatch(r"bytes=(\d*)-(\d*)", range_header)
        try:
            if not match or not any(match.groups()):
                raise ValueError
            first, last = match.groups()
            start = int(first) if first else max(0, size - int(last))
            end = min(int(last), size - 1) if first and last else size - 1
            if start > end or start >= size or start < 0:
                raise ValueError
        except ValueError:
            stream.close()
            response = HttpResponse(status=416)
            response["Content-Range"] = f"bytes */{size}"
        else:
            stream.seek(start)
            response = StreamingHttpResponse(file_chunks(stream, end - start + 1), status=206,
                                             content_type=FILE_TYPES[suffix])
            response["Content-Range"] = f"bytes {start}-{end}/{size}"
            response["Content-Length"] = end - start + 1
            response._resource_closers.append(stream.close)
    else:
        response = FileResponse(stream, content_type=FILE_TYPES[suffix])
    response["Accept-Ranges"] = "bytes"
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "default-src 'none'; sandbox"
    return response
