from django.db import transaction
from django.contrib.auth import get_user_model
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .creation import prepare_creation
from .models import Workout, WorkoutExercise, WorkoutSession
from .serializers import WorkoutSerializer, WorkoutStatusSerializer, WorkoutWriteSerializer


def own_workouts(user):
    # Duas consultas para ficha(s) + itens com exercícios, sem uma por cartão.
    return Workout.objects.filter(owner=user).prefetch_related(Prefetch(
        "items", queryset=WorkoutExercise.objects.select_related("exercise"),
    ))


@method_decorator(never_cache, name="dispatch")
@method_decorator(csrf_protect, name="dispatch")
class WorkoutListView(APIView):
    # SessionAuthentication e IsAuthenticated vêm da configuração global.
    def get(self, request):
        status = request.query_params.get("status", "active")
        if status not in ("active", "archived", "all"):
            raise ValidationError({"status": "Selecione active, archived ou all."})
        queryset = own_workouts(request.user)
        if status != "all":
            queryset = queryset.filter(is_active=status == "active")
        return Response(WorkoutSerializer(queryset, many=True).data)

    @transaction.atomic
    def post(self, request):
        fields, previous = prepare_creation(request, Workout)
        if previous is not None:
            return Response(WorkoutSerializer(own_workouts(request.user).get(pk=previous.pk)).data)
        serializer = WorkoutWriteSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        workout = serializer.save(**fields)
        return Response(WorkoutSerializer(own_workouts(request.user).get(pk=workout.pk)).data, status=201)


@method_decorator(never_cache, name="dispatch")
@method_decorator(csrf_protect, name="dispatch")
class WorkoutDetailView(APIView):
    @transaction.atomic
    def delete(self, request, pk):
        if request.data:
            raise ValidationError({"detail": "Não envie outros campos para excluir a ficha."})
        # Mesma ordem de start_session: usuário → ficha. Impede corrida com início.
        get_user_model().objects.select_for_update().get(pk=request.user.pk)
        workout = get_object_or_404(Workout.objects.select_for_update().filter(owner=request.user), pk=pk)
        current = WorkoutSession.objects.filter(owner=request.user, source_workout=workout, status=WorkoutSession.Status.IN_PROGRESS).first()
        if current:
            return Response({"detail": "Esta ficha tem um treino em andamento. Continue e finalize ou cancele antes de excluir a ficha.", "code": "workout_in_progress"}, status=409)
        # Itens planejados são CASCADE; source_workout no histórico é SET_NULL.
        workout.delete()
        return Response({"detail": "Ficha excluída. Sessões realizadas e compartilhamentos foram preservados."})

    def get(self, request, pk):
        workout = get_object_or_404(own_workouts(request.user), pk=pk)
        return Response(WorkoutSerializer(workout).data)

    @transaction.atomic
    def put(self, request, pk):
        workout = get_object_or_404(Workout.objects.select_for_update().filter(owner=request.user), pk=pk)
        serializer = WorkoutWriteSerializer(workout, data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(WorkoutSerializer(own_workouts(request.user).get(pk=pk)).data)

    @transaction.atomic
    def patch(self, request, pk):
        workout = get_object_or_404(Workout.objects.select_for_update().filter(owner=request.user), pk=pk)
        serializer = WorkoutStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        workout.is_active = serializer.validated_data["is_active"]
        workout.save(update_fields=["is_active", "updated_at"])
        return Response(WorkoutSerializer(own_workouts(request.user).get(pk=pk)).data)
