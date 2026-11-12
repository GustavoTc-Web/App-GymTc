from django.urls import path

from .views import WorkoutDetailView, WorkoutListView

app_name = "workouts"
urlpatterns = [
    path("", WorkoutListView.as_view(), name="list"),
    path("<int:pk>/", WorkoutDetailView.as_view(), name="detail"),
]
