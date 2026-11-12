from django.urls import path

from .views import WorkoutDetailView, WorkoutListView
from .session_views import CurrentSessionView, SessionDetailView, SessionListView

app_name = "workouts"
urlpatterns = [
    path("sessions/", SessionListView.as_view(), name="sessions"),
    path("sessions/current/", CurrentSessionView.as_view(), name="current-session"),
    path("sessions/<int:pk>/", SessionDetailView.as_view(), name="session-detail"),
    path("", WorkoutListView.as_view(), name="list"),
    path("<int:pk>/", WorkoutDetailView.as_view(), name="detail"),
]
