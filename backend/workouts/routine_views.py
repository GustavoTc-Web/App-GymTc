from datetime import datetime, time, timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import F, Q
from django.shortcuts import get_object_or_404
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
class RoutineApi(APIView):
    pass


def routine_state(user, managed=False):
    queryset = WeeklyRoutine.objects.filter(owner=user)
    if not managed:
        queryset = queryset.filter(is_active=True)
    routines = {}
    # Um único SELECT mantém cada nome e seus dias na mesma versão.
    for pk, name, active, day, workout, owner in queryset.order_by("name", "pk").values_list(
        "pk", "name", "is_active", "days__weekday", "days__workout_id", "days__workout__owner_id",
    ):
        routine = routines.setdefault(pk, {"id": pk, "name": name, "days": [None] * 7, "is_active": active})
        if owner == user.pk:
            routine["days"][day - 1] = workout
    active = next((item for item in routines.values() if item["is_active"]), None)
    if active and not managed:
        active = {"name": active["name"], "days": active["days"]}
    result = routine_for_week(user, active)
    if managed:
        result["archived"] = [item for item in routines.values() if not item["is_active"]]
    return result


def lock_routines(user):
    # Também serializa a primeira criação e segue a ordem usada ao excluir uma ficha.
    get_user_model().objects.select_for_update().get(pk=user.pk)
    return WeeklyRoutine.objects.filter(owner=user)


def write_schedule(request, routines, routine=None):
    serializer = WeeklyRoutineInput(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    workout_ids = {pk for pk in data["days"] if pk is not None}
    owned_ids = set(Workout.objects.select_for_update().filter(
        owner=request.user, pk__in=workout_ids,
    ).order_by("pk").values_list("pk", flat=True))
    if owned_ids != workout_ids:
        raise serializers.ValidationError({"days": "Escolha somente fichas da sua conta. Recarregue se uma ficha foi excluída."})
    if routine is None:
        routines.filter(is_active=True).update(is_active=False)
        routine = routines.create(owner=request.user, name=data["name"])
    else:
        routine.name = data["name"]
        routine.save(update_fields=["name"])
        routine.days.all().delete()
    WeeklyRoutineDay.objects.bulk_create([
        WeeklyRoutineDay(routine=routine, weekday=weekday, workout_id=pk)
        for weekday, pk in enumerate(data["days"], start=1)
        if pk is not None
    ])


class WeeklyRoutineView(RoutineApi):
    def get(self, request):
        return Response(routine_state(request.user))

    @transaction.atomic
    def put(self, request):
        routines = lock_routines(request.user)
        write_schedule(request, routines, routines.filter(is_active=True).first())
        return Response(routine_state(request.user))


class RoutineCollectionView(RoutineApi):
    def get(self, request):
        return Response(routine_state(request.user, managed=True))

    @transaction.atomic
    def post(self, request):
        write_schedule(request, lock_routines(request.user))
        return Response(routine_state(request.user, managed=True), status=201)


class RoutineDetailView(RoutineApi):
    @transaction.atomic
    def put(self, request, pk):
        routines = lock_routines(request.user)
        write_schedule(request, routines, get_object_or_404(routines, pk=pk))
        return Response(routine_state(request.user, managed=True))

    @transaction.atomic
    def patch(self, request, pk):
        routines = lock_routines(request.user)
        routine = get_object_or_404(routines, pk=pk)
        if not isinstance(request.data, dict) or set(request.data) != {"is_active"} or type(request.data["is_active"]) is not bool:
            raise serializers.ValidationError({"is_active": "Informe true ou false."})
        if request.data["is_active"]:
            routines.filter(is_active=True).exclude(pk=pk).update(is_active=False)
        routine.is_active = request.data["is_active"]
        routine.save(update_fields=["is_active"])
        return Response(routine_state(request.user, managed=True))

    @transaction.atomic
    def delete(self, request, pk):
        get_object_or_404(lock_routines(request.user), pk=pk).delete()
        return Response(routine_state(request.user, managed=True))
