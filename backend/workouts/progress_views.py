from django.db.models import Prefetch
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from exercises.models import Exercise
from .models import SessionExercise, SessionSet, WorkoutSession
from .pagination import ProgressPagination


def performed_exercises(user):
    return SessionExercise.objects.filter(session__owner=user, session__status=WorkoutSession.Status.COMPLETED, sets__completed=True).distinct()


@method_decorator(never_cache, name="dispatch")
class ProgressOriginsView(APIView):
    def get(self, request):
        records = performed_exercises(request.user)
        origins = records.filter(source_exercise__isnull=False).values("source_exercise_id", "source_exercise__name", "source_exercise__equipment", "source_exercise__is_active").order_by("source_exercise__name", "source_exercise_id").distinct()
        labels = dict(Exercise.Equipment.choices)
        return Response({"origins": [{"id": row["source_exercise_id"], "name": row["source_exercise__name"], "equipment_label": labels.get(row["source_exercise__equipment"], "Equipamento"), "is_active": row["source_exercise__is_active"]} for row in origins], "has_removed_origins": records.filter(source_exercise__isnull=True).exists()})


@method_decorator(never_cache, name="dispatch")
class ExerciseProgressView(APIView):
    def get(self, request):
        origin = request.query_params.get("origin", "")
        records = performed_exercises(request.user)
        if origin == "removed":
            records = records.filter(source_exercise__isnull=True)
        else:
            try:
                value = int(origin)
                if not 1 <= value <= 9223372036854775807:
                    raise ValueError
            except (ValueError, TypeError):
                raise ValidationError({"origin": "Selecione um exercício ou os registros sem origem."}) from None
            records = records.filter(source_exercise_id=value)
        records = records.select_related("session").prefetch_related(Prefetch("sets", queryset=SessionSet.objects.filter(completed=True))).order_by("-session__ended_at", "-session_id", "position", "id")
        paginator = ProgressPagination()
        page = paginator.paginate_queryset(records, request, view=self)
        return paginator.get_paginated_response([{
            "id": item.pk, "source_exercise_id": item.source_exercise_id, "exercise_name": item.exercise_name,
            "session_id": item.session_id, "workout_name": item.session.workout_name,
            "equipment": item.equipment, "equipment_label": item.equipment_label,
            "ended_at": item.session.ended_at, "position": item.position,
            "sets": [{"position": series.position, "load_kg": str(series.load_kg), "repetitions": series.repetitions} for series in item.sets.all()],
        } for item in page])
