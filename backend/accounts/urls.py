from django.urls import path

from . import views
from .profile_views import PhotoFileView, PhotoView
from .security_views import PasswordChangeView, ResetConfirmView, ResetRequestView

app_name = "accounts"
urlpatterns = [
    path("csrf/", views.csrf, name="csrf"),
    path("register/", views.RegisterView.as_view(), name="register"),
    path("login/", views.LoginView.as_view(), name="login"),
    path("me/", views.MeView.as_view(), name="me"),
    path("logout/", views.LogoutView.as_view(), name="logout"),
    path("photo/", PhotoView.as_view(), name="photo-update"),
    path("photo/<str:version>/", PhotoFileView.as_view(), name="photo"),
    path("password/change/", PasswordChangeView.as_view(), name="password-change"),
    path("password/reset/", ResetRequestView.as_view(), name="password-reset"),
    path("password/reset/confirm/", ResetConfirmView.as_view(), name="password-confirm"),
]
