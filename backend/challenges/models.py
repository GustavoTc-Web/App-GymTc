"""Grupos privados; não concedem acesso a fichas ou sessões pessoais."""

from django.conf import settings
from django.db import models, transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.utils import timezone

from accounts.photos import delete_old_photo


class PrivateGroup(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="responsible_groups")
    name = models.CharField(max_length=100)
    description = models.CharField(max_length=2000, blank=True)
    photo = models.FileField(upload_to="groups/photos/", blank=True)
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
    session = models.ForeignKey("workouts.WorkoutSession", on_delete=models.CASCADE, related_name="group_shares", null=True, blank=True)
    display_name = models.CharField(max_length=150, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    shared_at = models.DateTimeField(default=timezone.now)
    photo = models.FileField(upload_to="groups/check-ins/", blank=True)
    caption = models.CharField(max_length=500, blank=True)
    # Nulo somente no histórico anterior. O dia legado vem da sessão original.
    training_day = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["-shared_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["group", "session"], name="group_unique_session_share"),
            models.UniqueConstraint(fields=["group", "user", "training_day"], name="group_unique_check_in_day"),
            models.CheckConstraint(
                condition=models.Q(session__isnull=False, completed_at__isnull=False) |
                (models.Q(session__isnull=True, completed_at__isnull=True, training_day__isnull=False) & ~models.Q(photo="")),
                name="group_activity_has_valid_content",
            ),
        ]


@receiver(post_delete, sender=GroupActivity)
@receiver(post_delete, sender=PrivateGroup)
def remove_deleted_group_media(sender, instance, **kwargs):
    if instance.photo:
        name = instance.photo.name
        transaction.on_commit(lambda: delete_old_photo(name), using=kwargs["using"])
