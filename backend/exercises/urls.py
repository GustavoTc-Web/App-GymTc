from django.urls import path

from .views import ExerciseDemonstrationView, ExerciseListView, ExerciseMediaView, ExerciseMetadataView

urlpatterns = [
    path("<int:pk>/demonstration/", ExerciseDemonstrationView.as_view(), name="exercise-demonstration"),
    path("<int:pk>/media/", ExerciseMediaView.as_view(), name="exercise-media"),
    path("", ExerciseListView.as_view(), name="exercise-list"),
    path("metadata/", ExerciseMetadataView.as_view(), name="exercise-metadata"),
]
