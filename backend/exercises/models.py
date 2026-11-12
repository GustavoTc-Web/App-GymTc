from django.db import models


class Exercise(models.Model):
    class MuscleGroup(models.TextChoices):
        CHEST = "chest", "Peito"
        BACK = "back", "Costas"
        SHOULDERS = "shoulders", "Ombros"
        BICEPS = "biceps", "Bíceps"
        TRICEPS = "triceps", "Tríceps"
        FOREARMS = "forearms", "Antebraços"
        QUADRICEPS = "quadriceps", "Quadríceps"
        HAMSTRINGS = "hamstrings", "Posteriores de coxa"
        GLUTES = "glutes", "Glúteos"
        CALVES = "calves", "Panturrilhas"
        ADDUCTORS = "adductors", "Adutores"
        ABDOMINALS = "abdominals", "Abdômen"

    class Equipment(models.TextChoices):
        BARBELL = "barbell", "Barra"
        DUMBBELL = "dumbbell", "Halteres"
        MACHINE = "machine", "Máquina"
        CABLE = "cable", "Polia"
        BODYWEIGHT = "bodyweight", "Peso corporal"
        BAND = "band", "Elástico"
        KETTLEBELL = "kettlebell", "Kettlebell"
        OTHER = "other", "Outro"

    name = models.CharField("nome", max_length=150)
    muscle_group = models.CharField(
        "grupo muscular principal",
        max_length=20,
        choices=MuscleGroup.choices,
    )
    equipment = models.CharField(
        "equipamento",
        max_length=20,
        choices=Equipment.choices,
    )
    is_active = models.BooleanField("ativo", default=True)

    class Meta:
        ordering = ["name", "id"]
        verbose_name = "exercício"
        verbose_name_plural = "exercícios"

    def __str__(self):
        return self.name