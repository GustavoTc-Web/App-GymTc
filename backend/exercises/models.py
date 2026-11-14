from django.db import models
from django.conf import settings
from django.core.exceptions import ValidationError

from .media import demonstration_upload_to, validate_demonstration_file, validate_demonstration_url


class Exercise(models.Model):
    class MediaReviewStatus(models.TextChoices):
        PENDING = "pending", "Permissão pendente"
        AUTHORIZED = "authorized", "Uso autorizado"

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
    media_review_status = models.CharField(
        "revisão da permissão", max_length=10, choices=MediaReviewStatus.choices,
        default=MediaReviewStatus.PENDING,
        help_text="Pendente: rascunho só no Admin. Autorize apenas após verificar a permissão de uso.",
    )
    demonstration_file = models.FileField(
        "arquivo de demonstração", upload_to=demonstration_upload_to, blank=True,
        validators=[validate_demonstration_file],
        help_text="GIF até 8 MiB; MP4 ou WebM até 20 MiB. Use vídeos curtos. Arquivo ou link, nunca ambos.",
    )
    demonstration_url = models.URLField(
        "link de vídeo", blank=True, max_length=500, validators=[validate_demonstration_url],
        help_text="Somente link HTTPS direto de MP4/WebM do Wikimedia Commons (upload.wikimedia.org); não cole páginas ou HTML.",
    )
    media_source = models.CharField("origem/autoria da mídia", max_length=500, blank=True,
        help_text="Autor e fonte da mídia. Obrigatório para autorizar o uso.")
    media_license = models.CharField("licença ou permissão de uso", max_length=500, blank=True,
        help_text="Licença ou autorização e onde verificá-la. Obrigatório para autorizar; a conferência é sua responsabilidade.")
    execution_description = models.TextField("descrição textual da execução", max_length=5000, blank=True,
        help_text="Texto opcional para acompanhar a demonstração.")

    @property
    def has_demonstration(self):
        if (settings.DEBUG and settings.ALLOW_PENDING_DEMONSTRATIONS
                and self.media_review_status == self.MediaReviewStatus.PENDING):
            return bool(self.demonstration_file or self.demonstration_url)
        # Também falha de forma fechada se alguém ignorar full_clean()/Admin.
        return bool(
            self.media_review_status == self.MediaReviewStatus.AUTHORIZED
            and (self.demonstration_file or self.demonstration_url)
            and self.media_source.strip() and self.media_license.strip()
        )

    def clean(self):
        super().clean()
        errors = {}
        if self.demonstration_file and self.demonstration_url:
            errors["demonstration_url"] = "Escolha somente arquivo ou link. Limpe o anterior para trocar."
        if self.media_review_status == self.MediaReviewStatus.AUTHORIZED:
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
