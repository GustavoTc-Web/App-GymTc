from django.contrib import admin

from .models import Exercise
from .forms import ExerciseAdminForm


@admin.register(Exercise)
class ExerciseAdmin(admin.ModelAdmin):
    form = ExerciseAdminForm
    list_display = ("name", "muscle_group", "equipment", "is_active", "has_media")
    list_filter = ("muscle_group", "equipment", "is_active")
    search_fields = ("name",)
    fieldsets = (
        (None, {"fields": ("name", "muscle_group", "equipment", "is_active")}),
        ("Demonstração (opcional)", {"fields": (
            "demonstration_file", "demonstration_url", "media_source", "media_license", "execution_description",
        ), "description": "Confira a correspondência exata do exercício/equipamento e a permissão de uso antes de salvar."}),
    )

    @admin.display(boolean=True, description="Demonstração")
    def has_media(self, obj):
        return obj.has_demonstration
