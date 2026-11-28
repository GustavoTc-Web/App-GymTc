import hashlib
import re
import secrets
from datetime import date, timedelta
from pathlib import Path

from django.conf import settings
from django.db import transaction
from django.db.models import Count
from django.db.models.functions import Coalesce, TruncDate
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.debug import sensitive_post_parameters
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from accounts.photos import delete_old_photo, prepare_photo
from workouts.models import WorkoutSession
from .models import GroupActivity, GroupInvite, GroupMembership, PrivateGroup
from .serializers import GroupInput, GroupPhotoInput, InviteInput, ShareInput, StrictSerializer, validated

MAX_GROUP_PHOTO_BYTES = 5 * 1024 * 1024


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
    photo_url = reverse("challenges:group-photo-file", args=[group.pk, Path(group.photo.name).stem]) if group.photo else None
    return {"id": group.pk, "name": group.name, "description": group.description, "is_responsible": group.owner_id == user.pk, "photo_url": photo_url}


def invite_data(invite):
    return {"id": invite.pk, "created_at": invite.created_at, "expires_at": invite.expires_at,
            "status": "revoked" if invite.revoked_at else "expired" if invite.expires_at <= timezone.now() else "active"}


def activity_data(activity, user):
    return {
        "id": activity.pk, "display_name": activity.display_name or "Participante",
        "completed_at": activity.completed_at, "published_at": activity.shared_at,
        "is_own": activity.user_id == user.pk, "caption": activity.caption,
        "workout_linked": activity.session_id is not None,
        "photo_url": reverse("challenges:activity-photo", args=[activity.group_id, activity.pk]) if activity.photo else None,
        "author_photo_url": member_photo_url(activity.group_id, activity.user),
    }


def member_photo_url(group_id, user):
    if user.photo:
        return reverse("challenges:member-photo", args=[group_id, user.pk, Path(user.photo.name).stem])
    return None


def image_response(photo, version=None):
    if not photo or (version is not None and version != Path(photo.name).stem):
        raise Http404()
    try:
        response = FileResponse(photo.open("rb"), content_type="image/jpeg")
    except OSError:
        raise Http404() from None
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "default-src 'none'; sandbox"
    return response


def save_group_media(instance, upload, *, max_edge):
    photo = prepare_photo(upload, max_bytes=MAX_GROUP_PHOTO_BYTES, max_edge=max_edge)
    old_name = instance.photo.name
    instance.photo.save(photo.name, photo, save=False)
    try:
        instance.save()
    except Exception:
        delete_old_photo(instance.photo.name)
        raise
    if old_name:
        transaction.on_commit(lambda: delete_old_photo(old_name))


def dated_activities(group):
    # As linhas antigas mantêm o vínculo original e podem repetir um mesmo dia.
    return group.activities.annotate(check_in_day=Coalesce(
        "training_day", TruncDate("session__started_at", tzinfo=timezone.get_default_timezone()),
    ))


def close_group(group):
    old_name = group.photo.name
    group.closed_at = timezone.now()
    group.photo = ""
    group.save(update_fields=["closed_at", "updated_at", "photo"])
    if old_name:
        transaction.on_commit(lambda: delete_old_photo(old_name))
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
        members = [{"id": member.user_id, "display_name": member.user.first_name or "Participante", "is_responsible": member.user_id == group.owner_id,
                    "photo_url": member_photo_url(group.pk, member.user)}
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


class GroupPhotoView(GroupAPIView):
    parser_classes = [MultiPartParser, JSONParser]

    @transaction.atomic
    def post(self, request, pk):
        group = member_group(request.user, pk, lock=True)
        require_owner(group, request.user)
        data = validated(GroupPhotoInput, request.data)
        save_group_media(group, data["photo"], max_edge=512)
        return Response(summary(group, request.user))

    @transaction.atomic
    def delete(self, request, pk):
        group = member_group(request.user, pk, lock=True)
        require_owner(group, request.user)
        validated(StrictSerializer, request.data)
        old_name = group.photo.name
        group.photo = ""
        group.save(update_fields=["photo", "updated_at"])
        transaction.on_commit(lambda: delete_old_photo(old_name))
        return Response(summary(group, request.user))


class GroupPhotoFileView(GroupAPIView):
    def get(self, request, pk, version):
        group = member_group(request.user, pk)
        return image_response(group.photo, version)


class MemberPhotoView(GroupAPIView):
    def get(self, request, pk, user_id, version):
        group = member_group(request.user, pk)
        member = get_object_or_404(group.memberships.select_related("user"), user_id=user_id)
        return image_response(member.user.photo, version)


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
    invite = GroupInvite.objects.filter(token_hash=digest).first()
    if not invite:
        raise NotFound("Convite não encontrado. Confira o link ou peça outro ao responsável.")
    groups = PrivateGroup.objects.select_for_update() if lock else PrivateGroup.objects
    group = groups.filter(pk=invite.group_id, closed_at__isnull=True).first()
    if not group:
        raise NotFound("Este grupo foi encerrado.")
    # O responsável também usa o lock do grupo para revogar/encerrar.
    invite.refresh_from_db()
    if invite.revoked_at:
        raise NotFound("Este convite foi revogado. Peça um novo link ao responsável.")
    if invite.expires_at <= timezone.now():
        raise NotFound("Este convite expirou. Peça um novo link ao responsável.")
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
    parser_classes = [JSONParser, MultiPartParser]

    def get(self, request, pk):
        group = member_group(request.user, pk)
        paginator = ActivityPagination()
        page = paginator.paginate_queryset(group.activities.select_related("user"), request, view=self)
        return paginator.get_paginated_response([activity_data(activity, request.user) for activity in page])

    @transaction.atomic
    def post(self, request, pk):
        group = member_group(request.user, pk, lock=True)
        data = validated(ShareInput, request.data)
        session = None
        if "session_id" in data:
            session = get_object_or_404(WorkoutSession, pk=data["session_id"], owner=request.user, status=WorkoutSession.Status.COMPLETED)
            if "photo" not in data and not data["caption"]:
                existing = group.activities.filter(session=session, user=request.user).select_related("user").first()
                if existing:
                    return Response(activity_data(existing, request.user))

        published = timezone.now()
        day = timezone.localdate(session.started_at if session else published, timezone.get_default_timezone())
        if dated_activities(group).filter(user=request.user, check_in_day=day).exists():
            return Response({"detail": "Você já fez check-in neste grupo nesse dia de treino.", "code": "check_in_day_conflict"}, status=409)

        activity = GroupActivity(
            group=group, user=request.user, session=session,
            display_name=request.user.first_name.strip(), completed_at=session.ended_at if session else None,
            caption=data["caption"], training_day=day, shared_at=published,
        )
        if "photo" in data:
            save_group_media(activity, data["photo"], max_edge=1600)
        else:
            activity.save()
        return Response(activity_data(activity, request.user), status=201)


class ActivityPhotoView(GroupAPIView):
    def get(self, request, pk, activity_id):
        group = member_group(request.user, pk)
        activity = get_object_or_404(group.activities, pk=activity_id)
        return image_response(activity.photo)


class GroupRankingView(GroupAPIView):
    def get(self, request, pk):
        group = member_group(request.user, pk)
        month = request.query_params.get("month", timezone.localdate().strftime("%Y-%m"))
        try:
            if not re.fullmatch(r"[0-9]{4}-[0-9]{2}", month):
                raise ValueError
            start = date.fromisoformat(month + "-01")
            end = date(start.year + (start.month == 12), start.month % 12 + 1, 1)
        except ValueError:
            raise ValidationError({"month": "Informe um mês no formato AAAA-MM."}) from None
        totals = dict(dated_activities(group).filter(check_in_day__gte=start, check_in_day__lt=end)
                      .values("user_id").annotate(days=Count("check_in_day", distinct=True)).values_list("user_id", "days"))
        rows = [{
            "member_id": member.user_id, "display_name": member.user.first_name or "Participante",
            "photo_url": member_photo_url(group.pk, member.user), "check_in_days": totals.get(member.user_id, 0),
        } for member in group.memberships.select_related("user")]
        rows.sort(key=lambda row: (-row["check_in_days"], row["display_name"].casefold(), row["member_id"]))
        previous = None
        for index, row in enumerate(rows, 1):
            if row["check_in_days"] != previous:
                rank = index
                previous = row["check_in_days"]
            row["rank"] = rank
        return Response({"month": month, "results": rows})


class ActivityRemoveView(GroupAPIView):
    @transaction.atomic
    def post(self, request, pk, activity_id):
        validated(StrictSerializer, request.data)
        group = member_group(request.user, pk, lock=True)
        activity = get_object_or_404(group.activities, pk=activity_id, user=request.user)
        activity.delete()
        return Response({"detail": "Compartilhamento removido."})
