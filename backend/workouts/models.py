from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models


class Workout(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="workouts",
        verbose_name="usuários",
    )
    name = models.CharField("nome", max_length=100)
    description = models.TextField("descrição", blank=True)
    is_active = models.BooleanField("ativo", default=True)
    created_at = models.DateTimeField("criado em", auto_now_add=True)
    updated_at = models.DateTimeField("atualizado em", auto_now=True)
    creation_key = models.UUIDField(null=True, editable=False)
    creation_hash = models.CharField(max_length=64, blank=True, editable=False)

    class Meta:
        ordering = ["name", "id"]
        verbose_name = "ficha de treino"
        verbose_name_plural = "fichas de treino"
        constraints = [
            models.CheckConstraint(condition=models.Q(name__regex=r"\S"), name="workout_name_not_blank"),
            models.UniqueConstraint(fields=["owner", "creation_key"], name="workout_unique_creation"),
        ]

    def clean(self):
        super().clean()
        self.name = self.name.strip()
        if not self.name:
            raise ValidationError({"name": "Informe o nome do treino."})

    def save(self, *args, **kwargs):
        self.name = self.name.strip()
        return super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class WorkoutExercise(models.Model):
    workout = models.ForeignKey(Workout, on_delete=models.CASCADE, related_name="items", verbose_name="ficha")
    exercise = models.ForeignKey("exercises.Exercise", on_delete=models.PROTECT, related_name="workout_items", verbose_name="exercício")
    position = models.PositiveIntegerField("posição", validators=[MinValueValidator(1)])
    sets = models.PositiveIntegerField("séries planejadas", validators=[MinValueValidator(1)])
    repetitions_min = models.PositiveIntegerField("repetições mínimas", validators=[MinValueValidator(1)])
    repetitions_max = models.PositiveIntegerField("repetições máximas", validators=[MinValueValidator(1)])

    class Meta:
        ordering = ["position", "id"]
        verbose_name = "exercício da ficha"
        verbose_name_plural = "exercícios da ficha"
        constraints = [
            models.CheckConstraint(condition=models.Q(position__gt=0), name="workout_item_position_positive"),
            models.CheckConstraint(condition=models.Q(sets__gt=0), name="workout_item_sets_positive"),
            models.CheckConstraint(condition=models.Q(repetitions_min__gt=0), name="workout_item_reps_min_positive"),
            models.CheckConstraint(condition=models.Q(repetitions_max__gt=0), name="workout_item_reps_max_positive"),
            models.CheckConstraint(condition=models.Q(repetitions_max__gte=models.F("repetitions_min")), name="workout_item_reps_range"),
            # PostgreSQL confere a ordem final no commit: permite trocar 1 ↔ 2.
            models.UniqueConstraint(fields=["workout", "position"], name="workout_item_unique_position", deferrable=models.Deferrable.DEFERRED),
        ]

    def clean(self):
        super().clean()
        if self.repetitions_min is not None and self.repetitions_max is not None and self.repetitions_max < self.repetitions_min:
            raise ValidationError({"repetitions_max": "O máximo deve ser maior ou igual ao mínimo."})

    def __str__(self):
        return f"{self.workout} — {self.position}: {self.exercise}"


class WeeklyRoutine(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="weekly_routines")
    name = models.CharField("nome", max_length=100)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(name__regex=r"\S"), name="weekly_routine_name_not_blank"),
            models.UniqueConstraint(fields=["owner"], condition=models.Q(is_active=True), name="weekly_routine_one_active"),
        ]


class WeeklyRoutineDay(models.Model):
    routine = models.ForeignKey(WeeklyRoutine, on_delete=models.CASCADE, related_name="days")
    workout = models.ForeignKey(Workout, on_delete=models.CASCADE, related_name="routine_days")
    weekday = models.PositiveSmallIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["routine", "weekday"], name="weekly_routine_unique_day"),
            models.CheckConstraint(condition=models.Q(weekday__range=(1, 7)), name="weekly_routine_valid_day"),
        ]


class CardioSession(models.Model):
    class Modality(models.TextChoices):
        WALKING = "walking", "Caminhada"
        RUNNING = "running", "Corrida"
        CYCLING = "cycling", "Bicicleta"
        STAIRS = "stairs", "Escada"
        ELLIPTICAL = "elliptical", "Elíptico"
        OTHER = "other", "Outra"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="cardio_sessions")
    modality = models.CharField(max_length=12, choices=Modality.choices)
    performed_on = models.DateField()
    duration_minutes = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    distance_km = models.DecimalField(
        max_digits=8, decimal_places=3, null=True, blank=True, validators=[MinValueValidator(Decimal("0.001"))],
    )
    creation_key = models.UUIDField(null=True, editable=False)
    creation_hash = models.CharField(max_length=64, blank=True, editable=False)

    class Meta:
        ordering = ["-performed_on", "-id"]
        indexes = [models.Index(fields=["owner", "-performed_on", "-id"], name="cardio_owner_date_id")]
        constraints = [
            models.CheckConstraint(condition=models.Q(duration_minutes__gt=0), name="cardio_positive_duration"),
            models.CheckConstraint(condition=models.Q(distance_km__isnull=True) | models.Q(distance_km__gt=0), name="cardio_positive_distance"),
            models.UniqueConstraint(fields=["owner", "creation_key"], name="cardio_unique_creation"),
        ]


class WorkoutSession(models.Model):
    class Status(models.TextChoices):
        IN_PROGRESS = "in_progress", "Em andamento"
        COMPLETED = "completed", "Concluído"
        CANCELLED = "cancelled", "Cancelado"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="workout_sessions")
    source_workout = models.ForeignKey(Workout, null=True, on_delete=models.SET_NULL, related_name="sessions")
    start_key = models.UUIDField()
    workout_name = models.CharField(max_length=100)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.IN_PROGRESS)
    started_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    revision = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-started_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["owner"], condition=models.Q(status="in_progress"), name="session_one_in_progress_per_user"),
            models.UniqueConstraint(fields=["owner", "start_key"], name="session_unique_start_request"),
            models.CheckConstraint(condition=(models.Q(status="in_progress", ended_at__isnull=True) | models.Q(status__in=["completed", "cancelled"], ended_at__isnull=False)), name="session_valid_state_and_end"),
            models.CheckConstraint(condition=models.Q(ended_at__isnull=True) | models.Q(ended_at__gte=models.F("started_at")), name="session_end_after_start"),
        ]


class SessionExercise(models.Model):
    session = models.ForeignKey(WorkoutSession, on_delete=models.CASCADE, related_name="exercises")
    source_exercise = models.ForeignKey("exercises.Exercise", null=True, on_delete=models.SET_NULL, related_name="session_exercises")
    exercise_name = models.CharField(max_length=150)
    muscle_group = models.CharField(max_length=20)
    muscle_group_label = models.CharField(max_length=50)
    equipment = models.CharField(max_length=20)
    equipment_label = models.CharField(max_length=50)
    position = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    planned_sets = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    repetitions_min = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    repetitions_max = models.PositiveIntegerField(validators=[MinValueValidator(1)])

    class Meta:
        ordering = ["position", "id"]
        constraints = [
            models.UniqueConstraint(fields=["session", "position"], name="session_exercise_unique_position"),
            models.CheckConstraint(condition=models.Q(position__gt=0, planned_sets__gt=0, repetitions_min__gt=0, repetitions_max__gte=models.F("repetitions_min")), name="session_exercise_valid_plan"),
        ]


class SessionSet(models.Model):
    session_exercise = models.ForeignKey(SessionExercise, on_delete=models.CASCADE, related_name="sets")
    position = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    load_kg = models.DecimalField(max_digits=8, decimal_places=3, null=True, blank=True, validators=[MinValueValidator(0)])
    repetitions = models.PositiveIntegerField(null=True, blank=True, validators=[MinValueValidator(1)])
    completed = models.BooleanField(default=False)

    class Meta:
        ordering = ["position", "id"]
        constraints = [
            models.UniqueConstraint(fields=["session_exercise", "position"], name="session_set_unique_position"),
            models.CheckConstraint(condition=models.Q(position__gt=0), name="session_set_positive_position"),
            models.CheckConstraint(condition=models.Q(load_kg__isnull=True) | models.Q(load_kg__gte=0), name="session_set_nonnegative_load"),
            models.CheckConstraint(condition=models.Q(repetitions__isnull=True) | models.Q(repetitions__gt=0), name="session_set_positive_repetitions"),
            models.CheckConstraint(condition=models.Q(completed=False) | models.Q(load_kg__isnull=False, repetitions__isnull=False), name="session_set_completed_has_values"),
        ]
