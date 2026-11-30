from django import forms
from django.conf import settings
from django.urls import reverse

from .models import Exercise


class DemonstrationFileInput(forms.ClearableFileInput):
    template_name = "exercises/demonstration_file_input.html"

    def is_initial(self, value):
        return bool(value)

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        context["widget"]["media_url"] = self.media_url
        return context


class ExerciseAdminForm(forms.ModelForm):
    class Meta:
        model = Exercise
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        widget = DemonstrationFileInput(attrs={"accept": ".gif,.mp4,.webm"})
        widget.media_url = reverse("admin:exercises_exercise_demonstration_preview_media", args=[self.instance.pk]) if self.instance.pk else ""
        self.fields["demonstration_file"].widget = widget
        if settings.DEBUG and settings.ALLOW_PENDING_DEMONSTRATIONS:
            self.fields["media_review_status"].help_text = (
                "Modo local ativo: mídias pendentes também podem ser vistas no aplicativo. "
                "Isso não muda o status nem comprova a permissão de uso."
            )
