from django.urls import path

from . import views

app_name = "challenges"
urlpatterns = [
    path("", views.GroupListView.as_view(), name="groups"),
    path("invitation/preview/", views.InvitePreviewView.as_view(), name="invite-preview"),
    path("invitation/accept/", views.InviteAcceptView.as_view(), name="invite-accept"),
    path("<int:pk>/", views.GroupDetailView.as_view(), name="group-detail"),
    path("<int:pk>/photo/", views.GroupPhotoView.as_view(), name="group-photo"),
    path("<int:pk>/photo/<str:version>/", views.GroupPhotoFileView.as_view(), name="group-photo-file"),
    path("<int:pk>/members/<int:user_id>/photo/<str:version>/", views.MemberPhotoView.as_view(), name="member-photo"),
    path("<int:pk>/ranking/", views.GroupRankingView.as_view(), name="ranking"),
    path("<int:pk>/leave/", views.GroupLeaveView.as_view(), name="group-leave"),
    path("<int:pk>/close/", views.GroupCloseView.as_view(), name="group-close"),
    path("<int:pk>/members/<int:user_id>/remove/", views.MemberRemoveView.as_view(), name="member-remove"),
    path("<int:pk>/invites/", views.InviteListView.as_view(), name="invites"),
    path("<int:pk>/invites/<int:invite_id>/revoke/", views.InviteRevokeView.as_view(), name="invite-revoke"),
    path("<int:pk>/activity/", views.ActivityListView.as_view(), name="activities"),
    path("<int:pk>/activity/<int:activity_id>/photo/", views.ActivityPhotoView.as_view(), name="activity-photo"),
    path("<int:pk>/activity/<int:activity_id>/remove/", views.ActivityRemoveView.as_view(), name="activity-remove"),
]
