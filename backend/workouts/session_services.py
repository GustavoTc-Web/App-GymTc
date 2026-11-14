from django.contrib.auth import get_user_model
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import APIException, ValidationError

from exercises.models import Exercise
from .models import SessionExercise, SessionSet, Workout, WorkoutSession


class SessionConflict(APIException):
    status_code = 409
    default_detail = "Este treino foi alterado em outra aba. Recarregue os dados antes de continuar."
    default_code = "session_conflict"


def check_revision(session, revision):
    if session.revision != revision:
        raise SessionConflict()


@transaction.atomic
def start_session(user, workout_id, start_key):
    # Bloquear uma linha estável serializa até dois primeiros inícios simultâneos.
    get_user_model().objects.select_for_update().get(pk=user.pk)
    previous = WorkoutSession.objects.filter(owner=user, start_key=start_key).first()
    if previous:
        if previous.source_workout_id != workout_id:
            raise SessionConflict("Esta chave de início já foi usada para outra ficha.")
        return previous, False

    workout = get_object_or_404(Workout.objects.select_for_update().filter(owner=user), pk=workout_id)
    if not workout.is_active:
        raise ValidationError("Só é possível iniciar uma ficha ativa.")
    items = list(workout.items.all())
    if not items:
        raise ValidationError("Adicione exercícios à ficha antes de iniciar.")
    # Limite de materialização, sem alterar nem invalidar fichas antigas.
    if sum(item.sets for item in items) > 2000:
        raise ValidationError("Esta ficha excede o limite de 2.000 séries por sessão. Reduza o planejamento antes de iniciar.")
    current = WorkoutSession.objects.filter(owner=user, status=WorkoutSession.Status.IN_PROGRESS).first()
    if current:
        raise SessionConflict("Você já tem um treino em andamento. Retome-o antes de iniciar outro.")

    # Mesmo bloqueio e ordem usados ao editar fichas: ficha → catálogo por PK.
    exercises = {exercise.pk: exercise for exercise in Exercise.objects.select_for_update().filter(
        pk__in={item.exercise_id for item in items},
    ).order_by("pk")}
    session = WorkoutSession.objects.create(owner=user, source_workout=workout, workout_name=workout.name, start_key=start_key)
    for item in items:
        exercise = exercises[item.exercise_id]
        snapshot = SessionExercise.objects.create(
            session=session, source_exercise=exercise, exercise_name=exercise.name,
            muscle_group=exercise.muscle_group, muscle_group_label=exercise.get_muscle_group_display(),
            equipment=exercise.equipment, equipment_label=exercise.get_equipment_display(),
            position=item.position, planned_sets=item.sets,
            repetitions_min=item.repetitions_min, repetitions_max=item.repetitions_max,
        )
        SessionSet.objects.bulk_create([
            SessionSet(session_exercise=snapshot, position=position)
            for position in range(1, item.sets + 1)
        ])
    return session, True


@transaction.atomic
def save_progress(user, pk, data):
    session = get_object_or_404(WorkoutSession.objects.select_for_update().filter(owner=user), pk=pk)
    if session.status != WorkoutSession.Status.IN_PROGRESS:
        raise SessionConflict("Um treino encerrado não pode receber alterações.")
    sets = {item.pk: item for item in SessionSet.objects.filter(session_exercise__session=session)}
    if any(item["id"] not in sets for item in data["sets"]):
        raise ValidationError({"sets": "Há séries que não pertencem a este treino."})
    # Uma resposta perdida pode ser repetida sem nova revisão ou sobrescrita.
    unchanged = all(
        all(getattr(sets[item["id"]], field) == item[field] for field in ("load_kg", "repetitions", "completed"))
        for item in data["sets"]
    )
    if unchanged:
        return session
    check_revision(session, data["revision"])
    changed = []
    for values in data["sets"]:
        item = sets[values["id"]]
        for field in ("load_kg", "repetitions", "completed"):
            setattr(item, field, values[field])
        changed.append(item)
    SessionSet.objects.bulk_update(changed, ["load_kg", "repetitions", "completed"])
    session.revision += 1
    session.save(update_fields=["revision"])
    return session


@transaction.atomic
def end_session(user, pk, data):
    session = get_object_or_404(WorkoutSession.objects.select_for_update().filter(owner=user), pk=pk)
    if session.status == data["action"]:
        return session
    if session.status != WorkoutSession.Status.IN_PROGRESS:
        raise SessionConflict("Este treino já foi encerrado com outra situação.")
    check_revision(session, data["revision"])
    if data["action"] == WorkoutSession.Status.COMPLETED and not SessionSet.objects.filter(
        session_exercise__session=session, completed=True,
    ).exists():
        raise ValidationError("Conclua ao menos uma série antes de finalizar o treino.")
    session.status = data["action"]
    session.ended_at = timezone.now()
    session.revision += 1
    session.save(update_fields=["status", "ended_at", "revision"])
    return session
