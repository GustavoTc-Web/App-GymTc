from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils.html import format_html
from django.views.decorators.http import require_safe

from .delivery import demonstration_details, demonstration_file_response
from .models import Exercise
from .forms import ExerciseAdminForm


@admin.register(Exercise)
class ExerciseAdmin(admin.ModelAdmin):
    form = ExerciseAdminForm
    list_display = ("name", "muscle_group", "equipment", "is_active", "media_review_status", "has_media")
    list_filter = ("muscle_group", "equipment", "is_active", "media_review_status")
    search_fields = ("name",)
    readonly_fields = ("demonstration_preview",)
    fieldsets = (
        (None, {"fields": ("name", "muscle_group", "equipment", "is_active")}),
        ("Demonstração (opcional)", {"fields": (
            "media_review_status", "demonstration_file", "demonstration_url", "demonstration_preview",
            "media_source", "media_license", "execution_description",
        ), "description": "Salve como pendente para organizar. Você é responsável por verificar a mídia, sua origem e permissão antes de autorizar o uso."}),
    )

    @admin.display(boolean=True, description="Mídia cadastrada")
    def has_media(self, obj):
        return bool(obj.demonstration_file or obj.demonstration_url)

    @admin.display(description="Prévia administrativa")
    def demonstration_preview(self, obj):
        if not obj.pk or not self.has_media(obj):
            return "Salve um arquivo ou link para visualizar."
        return format_html('<a href="{}">Visualizar mídia salva no Admin</a>',
                           reverse("admin:exercises_exercise_demonstration_preview", args=[obj.pk]))

    def get_urls(self):
        return [
            path("<int:object_id>/demonstration-preview/", self.admin_site.admin_view(require_safe(self.preview)),
                 name="exercises_exercise_demonstration_preview"),
            path("<int:object_id>/demonstration-preview/media/", self.admin_site.admin_view(require_safe(self.preview_media)),
                 name="exercises_exercise_demonstration_preview_media"),
        ] + super().get_urls()

    def preview_object(self, request, object_id):
        obj = self.get_object(request, str(object_id))
        if obj is None:
            raise Http404
        if not self.has_view_or_change_permission(request, obj):
            raise PermissionDenied
        return obj

    def preview(self, request, object_id):
        obj = self.preview_object(request, object_id)
        media = demonstration_details(obj, reverse("admin:exercises_exercise_demonstration_preview_media", args=[obj.pk]))
        response = TemplateResponse(request, "admin/exercises/exercise/demonstration_preview.html", {
            **self.admin_site.each_context(request), "opts": self.model._meta,
            "title": f"Prévia: {obj.name}", "exercise": obj, "media": media,
            "change_url": reverse("admin:exercises_exercise_change", args=[obj.pk]),
        })
        response["Referrer-Policy"] = "no-referrer"
        return response

    def preview_media(self, request, object_id):
        return demonstration_file_response(request, self.preview_object(request, object_id))
