from datetime import datetime, time, timedelta

from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.utils.timezone import get_current_timezone, localtime, make_aware, now
from django.views.decorators.cache import never_cache
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Workout, WorkoutSession


def monday(day):
    return day - timedelta(days=day.weekday())


def improvement(previous, exercise, series):
    if previous is None or previous[0] != exercise.equipment:
        return None
    _, old_load, old_reps, _ = previous
    if series.repetitions == old_reps and series.load_kg > old_load:
        return "load"
    if series.load_kg == old_load and series.repetitions > old_reps:
        return "repetitions"
    return None


@method_decorator(never_cache, name="dispatch")
class ProgressWorkoutsView(APIView):
    def get(self, request):
        choices = Workout.objects.filter(
            owner=request.user, sessions__owner=request.user,
            sessions__status=WorkoutSession.Status.COMPLETED,
        ).values("id", "name", "is_active").distinct()
        return Response({"workouts": list(choices)})


@method_decorator(never_cache, name="dispatch")
class WorkoutProgressView(APIView):
    def get(self, request, pk):
        workout = get_object_or_404(Workout, owner=request.user, pk=pk)
        period = request.query_params.get("weeks", "4")
        if period not in ("4", "12"):
            raise ValidationError({"weeks": "Selecione 4 ou 12 semanas."})

        zone = get_current_timezone()
        cutoff = now()
        current_week = monday(localtime(cutoff, zone).date())
        first_week = current_week - timedelta(weeks=int(period) - 1)
        by_week = {
            first_week + timedelta(weeks=index): []
            for index in range(int(period))
        }
        sessions = WorkoutSession.objects.filter(
            owner=request.user, source_workout=workout, status=WorkoutSession.Status.COMPLETED,
            started_at__gte=make_aware(datetime.combine(first_week, time.min), zone),
            started_at__lte=cutoff, ended_at__lte=cutoff,
        ).prefetch_related("exercises__sets")
        for session in sessions:
            by_week[monday(localtime(session.started_at, zone).date())].append(session)

        weeks = []
        previous = {}
        for start, week_sessions in by_week.items():
            references = {}
            week_details = []
            for session in week_sessions:
                exercises = []
                for exercise in session.exercises.all():
                    series_details = []
                    exercise_id = exercise.source_exercise_id
                    # Uma origem removida ainda aparece, mas cada ocorrência é independente.
                    key = ("origin", exercise_id) if exercise_id is not None else ("snapshot", exercise.pk)
                    for series in exercise.sets.all():
                        row = {
                            "position": series.position, "completed": series.completed,
                            "load_kg": str(series.load_kg) if series.load_kg is not None else None,
                            "repetitions": series.repetitions,
                        }
                        series_details.append(row)
                        if not series.completed or key in references:
                            continue
                        last = previous.get(exercise_id)
                        change = improvement(last, exercise, series)
                        references[key] = {
                            "exercise_id": exercise.pk, "exercise_name": exercise.exercise_name,
                            "equipment": exercise.equipment, "equipment_label": exercise.equipment_label,
                            "session_id": session.pk,
                            "started_at": session.started_at, "series": row,
                            "improvement": change, "compared_week": last[3] if change else None,
                        }
                        if exercise_id is not None:
                            previous[exercise_id] = (exercise.equipment, series.load_kg, series.repetitions, start)
                    exercises.append({
                        "id": exercise.pk, "name": exercise.exercise_name, "position": exercise.position,
                        "equipment": exercise.equipment, "equipment_label": exercise.equipment_label,
                        "sets": series_details,
                    })
                week_details.append({
                    "id": session.pk, "name": session.workout_name,
                    "started_at": session.started_at, "exercises": exercises,
                })
            weeks.append({
                "starts_on": start, "ends_on": start + timedelta(days=6), "is_current": start == current_week,
                "references": list(references.values()), "sessions": week_details,
            })

        return Response({"time_zone": str(zone), "weeks": weeks[::-1]})
