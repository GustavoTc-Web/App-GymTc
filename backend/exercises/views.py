import re
from pathlib import Path

from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import FileResponse, HttpResponse, StreamingHttpResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.generics import ListAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .media import FILE_TYPES, supported_video
from .models import Exercise
from .serializers import ExerciseSerializer


class ExerciseListView(ListAPIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAuthenticated]
    serializer_class = ExerciseSerializer
    queryset = Exercise.objects.filter(is_active=True)

    def get_queryset(self):
        # Filtrar no banco, antes de qualquer paginação feita pelo ListAPIView.
        queryset = super().get_queryset()
        search = self.request.query_params.get("search", "").strip()
        muscle_group = self.request.query_params.get("muscle_group", "").strip()
        equipment = self.request.query_params.get("equipment", "").strip()

        if search:
            queryset = queryset.filter(name__icontains=search)
        if muscle_group:
            if muscle_group not in Exercise.MuscleGroup.values:
                raise ValidationError({"muscle_group": ["Selecione um grupo muscular válido."]})
            queryset = queryset.filter(muscle_group=muscle_group)
        if equipment:
            if equipment not in Exercise.Equipment.values:
                raise ValidationError({"equipment": ["Selecione um equipamento válido."]})
            queryset = queryset.filter(equipment=equipment)
        return queryset


class ExerciseMetadataView(APIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({
            "muscle_groups": [
                {"value": value, "label": label}
                for value, label in Exercise.MuscleGroup.choices
            ],
            "muscle_group_sections": [{
                "value": "legs", "label": "Pernas",
                "groups": [Exercise.MuscleGroup.QUADRICEPS, Exercise.MuscleGroup.HAMSTRINGS,
                           Exercise.MuscleGroup.GLUTES, Exercise.MuscleGroup.CALVES, Exercise.MuscleGroup.ADDUCTORS],
            }],
            "equipment": [
                {"value": value, "label": label}
                for value, label in Exercise.Equipment.choices
            ],
        })


@method_decorator(never_cache, name="dispatch")
class ExerciseDemonstrationView(APIView):
    """Current catalog content, including inactive exercises still used by a session."""

    def get(self, request, pk):
        exercise = get_object_or_404(Exercise, pk=pk)
        if not exercise.has_demonstration:
            raise NotFound("Este exercício ainda não tem demonstração.")
        result = {
            "name": exercise.name,
            "source": exercise.media_source,
            "license": exercise.media_license,
            "description": exercise.execution_description,
        }
        if exercise.demonstration_file:
            suffix = Path(exercise.demonstration_file.name).suffix.lower()
            if suffix not in FILE_TYPES:
                raise NotFound("Formato de demonstração indisponível.")
            result.update(kind="gif" if suffix == ".gif" else "video",
                          url=reverse("exercise-media", args=[exercise.pk]))
        else:
            try:
                result.update(kind="video", **supported_video(exercise.demonstration_url))
            except DjangoValidationError:
                raise NotFound("O link da demonstração não está disponível.")
        return Response(result)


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


@method_decorator(never_cache, name="dispatch")
class ExerciseMediaView(APIView):
    """Private file delivery with single byte ranges for native video controls."""

    def get(self, request, pk):
        exercise = get_object_or_404(Exercise, pk=pk)
        field = exercise.demonstration_file
        suffix = Path(field.name).suffix.lower() if field else ""
        if suffix not in FILE_TYPES:
            raise NotFound("Demonstração indisponível.")
        try:
            size = field.size
            stream = field.open("rb")
        except OSError:
            raise NotFound("O arquivo de demonstração não foi encontrado.")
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
