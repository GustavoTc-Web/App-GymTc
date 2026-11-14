from django.db.models import Exists, OuterRef, Prefetch, Subquery

from .models import SessionExercise, SessionSet, WorkoutSession
from .session_serializers import SessionSetSerializer


def last_performances(user, session):
    """Referências por ID de origem, anteriores ao início desta sessão; só leitura."""
    source_ids = list(
        session.exercises.filter(source_exercise__isnull=False)
        .order_by().values_list("source_exercise_id", flat=True).distinct()
    )
    if not source_ids:
        return []

    # A subconsulta é parte de um único SQL, não uma ida ao banco por exercício.
    latest_session = SessionExercise.objects.filter(
        source_exercise_id=OuterRef("source_exercise_id"),
        session__owner=user,
        session__status=WorkoutSession.Status.COMPLETED,
        session__ended_at__lte=session.started_at,
        sets__completed=True,
    ).exclude(session_id=session.pk).order_by("-session__ended_at", "-session_id").values("session_id")[:1]
    performed_sets = SessionSet.objects.filter(completed=True)
    history = (
        SessionExercise.objects.filter(
            source_exercise_id__in=source_ids,
            session__owner=user,
            session_id=Subquery(latest_session),
        )
        .filter(Exists(performed_sets.filter(session_exercise_id=OuterRef("pk"))))
        .select_related("session").prefetch_related(Prefetch("sets", queryset=performed_sets))
        .order_by("source_exercise_id", "position", "id")
    )

    references = dict.fromkeys(sorted(source_ids))
    for exercise in history:
        source_id = exercise.source_exercise_id
        if references[source_id] is None:
            references[source_id] = {
                "session_id": exercise.session_id,
                "ended_at": exercise.session.ended_at.isoformat(),
                "occurrences": [],
            }
        # Repetições do exercício na sessão anterior permanecem separadas pela
        # posição original; não somar, escolher a melhor nem renumerar séries.
        references[source_id]["occurrences"].append({
            "position": exercise.position,
            "sets": SessionSetSerializer(exercise.sets.all(), many=True).data,
        })
    return [{"source_exercise_id": source_id, "last_performance": value}
            for source_id, value in references.items()]
