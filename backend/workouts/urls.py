from django.urls import path

from .cardio_views import CardioDetailView, CardioListView

from .views import WorkoutDetailView, WorkoutListView
from .session_views import CurrentSessionView, LastPerformanceView, SessionDetailView, SessionListView
from .progress_views import ExerciseProgressView, ProgressOriginsView
from .workout_progress import ProgressWorkoutsView, WorkoutProgressView
from .routine_views import RoutineCollectionView, RoutineDetailView, WeeklyRoutineView

app_name = "workouts"
urlpatterns = [
    path("cardio/", CardioListView.as_view(), name="cardio"),
    path("cardio/<int:pk>/", CardioDetailView.as_view(), name="cardio-detail"),
    path("routine/", WeeklyRoutineView.as_view(), name="routine"),
    path("routines/", RoutineCollectionView.as_view(), name="routines"),
    path("routines/<int:pk>/", RoutineDetailView.as_view(), name="routine-detail"),
    path("progress/workouts/", ProgressWorkoutsView.as_view(), name="progress-workouts"),
    path("progress/workouts/<int:pk>/", WorkoutProgressView.as_view(), name="workout-progress"),
    path("progress/origins/", ProgressOriginsView.as_view(), name="progress-origins"),
    path("progress/exercises/", ExerciseProgressView.as_view(), name="exercise-progress"),
    path("sessions/", SessionListView.as_view(), name="sessions"),
    path("sessions/current/", CurrentSessionView.as_view(), name="current-session"),
    path("sessions/<int:pk>/", SessionDetailView.as_view(), name="session-detail"),
    path("sessions/<int:pk>/last-performance/", LastPerformanceView.as_view(), name="last-performance"),
    path("", WorkoutListView.as_view(), name="list"),
    path("<int:pk>/", WorkoutDetailView.as_view(), name="detail"),
]
