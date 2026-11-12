from django.urls import path

from .views import ExerciseListView, ExerciseMetadataView

urlpatterns = [
    path("", ExerciseListView.as_view(), name="exercise-list"),
    path("metadata/", ExerciseMetadataView.as_view(), name="exercise-metadata"),
]
