"""Grupos privados; não concedem acesso a fichas ou sessões pessoais."""

from django.conf import settings
from django.db import models
from django.utils import timezone


class PrivateGroup(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="responsible_groups")
    name = models.CharField(max_length=100)
    description = models.CharField(max_length=2000, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["name", "id"]
        constraints = [models.CheckConstraint(condition=models.Q(name__regex=r"\S"), name="group_name_not_blank")]


class GroupMembership(models.Model):
    group = models.ForeignKey(PrivateGroup, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="group_memberships")
    joined_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["joined_at", "id"]
        constraints = [models.UniqueConstraint(fields=["group", "user"], name="group_unique_member")]


class GroupInvite(models.Model):
    group = models.ForeignKey(PrivateGroup, on_delete=models.CASCADE, related_name="invites")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    token_hash = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [models.CheckConstraint(condition=models.Q(expires_at__gt=models.F("created_at")), name="invite_expiration_after_creation")]


class GroupActivity(models.Model):
    group = models.ForeignKey(PrivateGroup, on_delete=models.CASCADE, related_name="activities")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    # Referência interna para validar autoria/duplicatas, nunca serializada ao grupo.
    session = models.ForeignKey("workouts.WorkoutSession", on_delete=models.CASCADE, related_name="group_shares")
    display_name = models.CharField(max_length=150, blank=True)
    completed_at = models.DateTimeField()
    shared_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-shared_at", "-id"]
        constraints = [models.UniqueConstraint(fields=["group", "session"], name="group_unique_session_share")]
