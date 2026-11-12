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

    class Meta:
        ordering = ["name", "id"]
        verbose_name = "ficha de treino"
        verbose_name_plural = "fichas de treino"
        constraints = [
            models.CheckConstraint(condition=models.Q(name__regex=r"\S"), name="workout_name_not_blank"),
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
