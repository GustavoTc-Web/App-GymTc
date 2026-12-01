from datetime import datetime, time, timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import WeeklyRoutine, WeeklyRoutineDay, Workout, WorkoutSession


class WeeklyRoutineInput(serializers.Serializer):
    name = serializers.CharField(max_length=WeeklyRoutine._meta.get_field("name").max_length)
    days = serializers.ListField(
        child=serializers.IntegerField(allow_null=True, min_value=1, max_value=9223372036854775807),
        min_length=7,
        max_length=7,
    )

    def validate(self, attrs):
        if set(self.initial_data) - set(self.fields):
            raise serializers.ValidationError("Envie somente o nome e os sete dias da rotina.")
        return attrs


def routine_for_week(user, routine):
    today = timezone.localdate()
    monday = today - timedelta(days=today.weekday())
    dates = [monday + timedelta(days=index) for index in range(7)]
    sessions = [None] * 7
    if routine and any(routine["days"]):
        zone = timezone.get_current_timezone()
        start = datetime.combine(monday, time.min, tzinfo=zone)
        end = datetime.combine(monday + timedelta(days=7), time.min, tzinfo=zone)
        # Sessões concluídas usam a data exibida em Progresso → Sessões. Uma sessão em andamento ainda só tem início.
        candidates = WorkoutSession.objects.filter(
            Q(status=WorkoutSession.Status.COMPLETED, ended_at__gte=start, ended_at__lt=end)
            | Q(status=WorkoutSession.Status.IN_PROGRESS, started_at__gte=start, started_at__lt=end),
            owner=user, source_workout_id__in=routine["days"],
        ).order_by(F("ended_at").desc(nulls_first=True), "-id").values_list(
            "id", "source_workout_id", "status", "started_at", "ended_at",
        )
        for session_id, workout_id, status, started_at, ended_at in candidates:
            day = (timezone.localtime(ended_at or started_at, zone).date() - monday).days
            if routine["days"][day] == workout_id and sessions[day] is None:
                sessions[day] = {"id": session_id, "status": status}
    return {"routine": routine, "today": today.isoweekday(), "dates": dates, "sessions": sessions}


@method_decorator(never_cache, name="dispatch")
@method_decorator(csrf_protect, name="dispatch")
class WeeklyRoutineView(APIView):
    def get(self, request):
        # Um único SELECT mantém o nome e os dias na mesma versão da rotina.
        rows = list(WeeklyRoutine.objects.filter(owner=request.user).values_list(
            "name", "days__weekday", "days__workout_id", "days__workout__owner_id",
        ))
        routine = None
        if rows:
            days = [None] * 7
            for _, weekday, workout_id, workout_owner in rows:
                if workout_owner == request.user.pk:
                    days[weekday - 1] = workout_id
            routine = {"name": rows[0][0], "days": days}
        return Response(routine_for_week(request.user, routine))

    @transaction.atomic
    def put(self, request):
        serializer = WeeklyRoutineInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        # Mesma ordem de bloqueio da exclusão de ficha: usuário → fichas.
        get_user_model().objects.select_for_update().get(pk=request.user.pk)
        workout_ids = {workout_id for workout_id in data["days"] if workout_id is not None}
        owned_ids = set(Workout.objects.select_for_update().filter(
            owner=request.user, pk__in=workout_ids,
        ).order_by("pk").values_list("pk", flat=True))
        if owned_ids != workout_ids:
            raise serializers.ValidationError({"days": "Escolha somente fichas da sua conta. Recarregue se uma ficha foi excluída."})
        routine, _ = WeeklyRoutine.objects.update_or_create(owner=request.user, defaults={"name": data["name"]})
        routine.days.all().delete()
        WeeklyRoutineDay.objects.bulk_create([
            WeeklyRoutineDay(routine=routine, weekday=weekday, workout_id=workout_id)
            for weekday, workout_id in enumerate(data["days"], start=1)
            if workout_id is not None
        ])
        return Response(routine_for_week(request.user, data))
