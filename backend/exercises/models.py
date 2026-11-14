from django.db import models
from django.core.exceptions import ValidationError

from .media import demonstration_upload_to, validate_demonstration_file, validate_demonstration_url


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
    demonstration_file = models.FileField(
        "arquivo de demonstração", upload_to=demonstration_upload_to, blank=True,
        validators=[validate_demonstration_file],
        help_text="GIF até 8 MiB; MP4 ou WebM até 20 MiB. Use vídeos curtos. Arquivo ou link, nunca ambos.",
    )
    demonstration_url = models.URLField(
        "link de vídeo", blank=True, max_length=500, validators=[validate_demonstration_url],
        help_text="Somente link HTTPS direto de MP4/WebM do Wikimedia Commons (upload.wikimedia.org); não cole páginas ou HTML.",
    )
    media_source = models.CharField("origem/autoria da mídia", max_length=500, blank=True)
    media_license = models.CharField("licença ou permissão de uso", max_length=500, blank=True,
        help_text="Registre a licença verificável ou a autorização e onde consultá-la; não presuma permissão.")
    execution_description = models.TextField("descrição textual da execução", max_length=5000, blank=True)

    @property
    def has_demonstration(self):
        return bool(self.demonstration_file or self.demonstration_url)

    def clean(self):
        super().clean()
        errors = {}
        if self.demonstration_file and self.demonstration_url:
            errors["demonstration_url"] = "Escolha somente arquivo ou link. Limpe o anterior para trocar."
        if self.has_demonstration:
            for field in ("media_source", "media_license"):
                if not getattr(self, field).strip():
                    errors[field] = "Informe a origem e a licença/permissão verificável da mídia."
        if errors:
            raise ValidationError(errors)

    class Meta:
        ordering = ["name", "id"]
        verbose_name = "exercício"
        verbose_name_plural = "exercícios"

    def __str__(self):
        return self.name
