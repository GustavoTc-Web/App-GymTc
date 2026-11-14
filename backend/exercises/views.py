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

from .delivery import demonstration_details, demonstration_file_response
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
        return Response(demonstration_details(exercise, reverse("exercise-media", args=[exercise.pk])))


@method_decorator(never_cache, name="dispatch")
class ExerciseMediaView(APIView):
    """Private file delivery with single byte ranges for native video controls."""

    def get(self, request, pk):
        exercise = get_object_or_404(Exercise, pk=pk)
        # Validar a revisão ANTES de abrir o arquivo ou processar Range/HEAD.
        if not exercise.has_demonstration:
            raise NotFound("Demonstração indisponível.")
        return demonstration_file_response(request, exercise)
