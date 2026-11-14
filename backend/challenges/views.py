import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.debug import sensitive_post_parameters
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from workouts.models import WorkoutSession
from .models import GroupActivity, GroupInvite, GroupMembership, PrivateGroup
from .serializers import GroupInput, InviteInput, ShareInput, StrictSerializer, validated


@method_decorator(never_cache, name="dispatch")
@method_decorator(csrf_protect, name="dispatch")
@method_decorator(sensitive_post_parameters("token"), name="dispatch")
class GroupAPIView(APIView):
    # Sessão e IsAuthenticated globais. CSRF também validado pelo middleware.
    pass


def member_group(user, pk, *, lock=False):
    groups = PrivateGroup.objects.filter(closed_at__isnull=True)
    if lock:
        groups = groups.select_for_update()
    group = get_object_or_404(groups, pk=pk)
    # Reavaliar participação DEPOIS de adquirir o lock (remoção concorrente).
    if not group.memberships.filter(user=user).exists():
        raise NotFound()
    return group


def require_owner(group, user):
    if group.owner_id != user.pk:
        raise PermissionDenied("Somente o responsável pode realizar esta ação.")


def summary(group, user):
    return {"id": group.pk, "name": group.name, "description": group.description, "is_responsible": group.owner_id == user.pk}


def invite_data(invite):
    return {"id": invite.pk, "created_at": invite.created_at, "expires_at": invite.expires_at,
            "status": "revoked" if invite.revoked_at else "expired" if invite.expires_at <= timezone.now() else "active"}


def activity_data(activity, user):
    return {"id": activity.pk, "display_name": activity.display_name or "Participante", "completed_at": activity.completed_at, "is_own": activity.user_id == user.pk}


def close_group(group):
    group.closed_at = timezone.now()
    group.save(update_fields=["closed_at", "updated_at"])
    group.invites.filter(revoked_at__isnull=True).update(revoked_at=group.closed_at)
    group.activities.all().delete()


class GroupListView(GroupAPIView):
    def get(self, request):
        groups = PrivateGroup.objects.filter(memberships__user=request.user, closed_at__isnull=True)
        return Response([summary(group, request.user) for group in groups])

    @transaction.atomic
    def post(self, request):
        data = validated(GroupInput, request.data)
        group = PrivateGroup.objects.create(owner=request.user, **data)
        GroupMembership.objects.create(group=group, user=request.user)
        return Response(summary(group, request.user), status=201)


class GroupDetailView(GroupAPIView):
    def get(self, request, pk):
        group = member_group(request.user, pk)
        members = [{"id": member.user_id, "display_name": member.user.first_name or "Participante", "is_responsible": member.user_id == group.owner_id}
                   for member in group.memberships.select_related("user")]
        return Response({**summary(group, request.user), "members": members})

    @transaction.atomic
    def patch(self, request, pk):
        group = member_group(request.user, pk, lock=True)
        require_owner(group, request.user)
        data = validated(GroupInput, request.data, partial=True)
        for key, value in data.items():
            setattr(group, key, value)
        group.save(update_fields=[*data, "updated_at"])
        return Response(summary(group, request.user))


class GroupLeaveView(GroupAPIView):
    @transaction.atomic
    def post(self, request, pk):
        validated(StrictSerializer, request.data)
        group = member_group(request.user, pk, lock=True)
        if group.owner_id == request.user.pk:
            if group.memberships.exclude(user=request.user).exists():
                raise ValidationError({"detail": "O responsável não pode sair enquanto houver outros membros. Você pode encerrar o grupo com confirmação."})
            close_group(group)
        else:
            group.activities.filter(user=request.user).delete()
            group.memberships.filter(user=request.user).delete()
        return Response({"detail": "Você saiu do grupo."})


class GroupCloseView(GroupAPIView):
    @transaction.atomic
    def post(self, request, pk):
        validated(StrictSerializer, request.data)
        group = member_group(request.user, pk, lock=True)
        require_owner(group, request.user)
        close_group(group)
        return Response({"detail": "Grupo encerrado. Os treinos pessoais foram preservados."})


class MemberRemoveView(GroupAPIView):
    @transaction.atomic
    def post(self, request, pk, user_id):
        validated(StrictSerializer, request.data)
        group = member_group(request.user, pk, lock=True)
        require_owner(group, request.user)
        if user_id == group.owner_id:
            raise ValidationError({"detail": "O responsável não pode remover a si mesmo. Use Sair ou Encerrar grupo."})
        member = get_object_or_404(group.memberships, user_id=user_id)
        group.activities.filter(user_id=user_id).delete()
        member.delete()
        return Response({"detail": "Membro removido."})


class InviteListView(GroupAPIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "group_invites"

    def get(self, request, pk):
        group = member_group(request.user, pk)
        require_owner(group, request.user)
        return Response([invite_data(invite) for invite in group.invites.all()])

    @transaction.atomic
    def post(self, request, pk):
        validated(StrictSerializer, request.data)
        group = member_group(request.user, pk, lock=True)
        require_owner(group, request.user)
        if not settings.APP_PUBLIC_ORIGIN:
            raise ValidationError({"detail": "A origem da aplicação precisa ser configurada antes de gerar convites."})
        token = secrets.token_urlsafe(32)
        invite = GroupInvite.objects.create(group=group, created_by=request.user, token_hash=hashlib.sha256(token.encode()).hexdigest(), expires_at=timezone.now() + timedelta(days=7))
        # Fragmento não vai ao servidor nem ao Referer. Token só nesta resposta.
        return Response({**invite_data(invite), "url": f"{settings.APP_PUBLIC_ORIGIN}/#/convite/{token}"}, status=201)


class InviteRevokeView(GroupAPIView):
    @transaction.atomic
    def post(self, request, pk, invite_id):
        validated(StrictSerializer, request.data)
        group = member_group(request.user, pk, lock=True)
        require_owner(group, request.user)
        invite = get_object_or_404(group.invites, pk=invite_id)
        if not invite.revoked_at:
            invite.revoked_at = timezone.now()
            invite.save(update_fields=["revoked_at"])
        return Response(invite_data(invite))


def invitation(data, *, lock=False):
    token = validated(InviteInput, data)["token"]
    digest = hashlib.sha256(token.encode()).hexdigest()
    invite = get_object_or_404(GroupInvite, token_hash=digest)
    groups = PrivateGroup.objects.select_for_update() if lock else PrivateGroup.objects
    group = get_object_or_404(groups, pk=invite.group_id, closed_at__isnull=True)
    # O responsável também usa o lock do grupo para revogar/encerrar.
    invite.refresh_from_db()
    if invite.revoked_at or invite.expires_at <= timezone.now():
        raise NotFound("Convite indisponível ou expirado. Peça um novo convite ao responsável.")
    return group, invite


class InvitePreviewView(GroupAPIView):
    def post(self, request):
        group, invite = invitation(request.data)
        return Response({"name": group.name, "expires_at": invite.expires_at, "is_member": group.memberships.filter(user=request.user).exists()})


class InviteAcceptView(GroupAPIView):
    @transaction.atomic
    def post(self, request):
        group, _ = invitation(request.data, lock=True)
        _, created = GroupMembership.objects.get_or_create(group=group, user=request.user)
        return Response(summary(group, request.user), status=201 if created else 200)


class ActivityPagination(PageNumberPagination):
    page_size = 20


class ActivityListView(GroupAPIView):
    def get(self, request, pk):
        group = member_group(request.user, pk)
        paginator = ActivityPagination()
        page = paginator.paginate_queryset(group.activities.all(), request, view=self)
        return paginator.get_paginated_response([activity_data(activity, request.user) for activity in page])

    @transaction.atomic
    def post(self, request, pk):
        data = validated(ShareInput, request.data)
        group = member_group(request.user, pk, lock=True)
        session = get_object_or_404(WorkoutSession, pk=data["session_id"], owner=request.user, status=WorkoutSession.Status.COMPLETED)
        activity, created = GroupActivity.objects.get_or_create(group=group, session=session, defaults={"user": request.user, "display_name": request.user.first_name.strip(), "completed_at": session.ended_at})
        return Response(activity_data(activity, request.user), status=201 if created else 200)


class ActivityRemoveView(GroupAPIView):
    @transaction.atomic
    def post(self, request, pk, activity_id):
        validated(StrictSerializer, request.data)
        group = member_group(request.user, pk, lock=True)
        activity = get_object_or_404(group.activities, pk=activity_id, user=request.user)
        activity.delete()
        return Response({"detail": "Compartilhamento removido."})
