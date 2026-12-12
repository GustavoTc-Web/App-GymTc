from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from django.db.models import Count, DateField, Sum
from django.db.models.functions import TruncWeek
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from rest_framework import generics, serializers
from rest_framework.response import Response

from .creation import prepare_creation
from .models import CardioSession
from .pagination import ProgressPagination

WEEK_COUNT = 8


class CardioSessionSerializer(serializers.ModelSerializer):
    modality_label = serializers.CharField(source="get_modality_display", read_only=True)
    pace_seconds_per_km = serializers.SerializerMethodField()

    class Meta:
        model = CardioSession
        fields = ("id", "modality", "modality_label", "performed_on", "duration_minutes", "distance_km", "pace_seconds_per_km")

    def validate(self, attrs):
        if set(self.initial_data) - {"modality", "performed_on", "duration_minutes", "distance_km"}:
            raise serializers.ValidationError("Envie somente modalidade, data, duração e distância.")
        return attrs

    def validate_performed_on(self, value):
        if value > timezone.localdate():
            raise serializers.ValidationError("Escolha hoje ou uma data anterior.")
        return value

    def get_pace_seconds_per_km(self, session):
        if session.modality in (CardioSession.Modality.RUNNING, CardioSession.Modality.WALKING) and session.distance_km:
            return int((Decimal(session.duration_minutes * 60) / session.distance_km).to_integral_value(rounding=ROUND_HALF_UP))
        return None


@method_decorator(never_cache, name="dispatch")
@method_decorator(csrf_protect, name="dispatch")
class CardioListView(generics.ListCreateAPIView):
    serializer_class = CardioSessionSerializer
    pagination_class = ProgressPagination

    def get_queryset(self):
        return CardioSession.objects.filter(owner=self.request.user)

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        modality = request.query_params.get("modality")
        if modality:
            if modality not in CardioSession.Modality.values:
                raise serializers.ValidationError({"modality": "Escolha uma modalidade válida."})
            queryset = queryset.filter(modality=modality)

        today = timezone.localdate()
        monday = today - timedelta(days=today.weekday())
        first_week = monday - timedelta(weeks=WEEK_COUNT - 1)
        totals = queryset.filter(performed_on__range=(first_week, today)).order_by().annotate(
            week=TruncWeek("performed_on", output_field=DateField()),
        ).values("week").annotate(minutes=Sum("duration_minutes"), sessions=Count("id"))
        by_week = {row["week"]: (row["minutes"], row["sessions"]) for row in totals}
        weeks = []
        for index in range(WEEK_COUNT):
            start = first_week + timedelta(weeks=index)
            minutes, sessions = by_week.get(start, (0, 0))
            weeks.append({"starts_on": start, "minutes": minutes, "sessions": sessions})

        page = self.paginate_queryset(queryset)
        response = self.get_paginated_response(self.get_serializer(page, many=True).data)
        response.data.update({
            "today": today,
            "weeks": weeks,
            "modalities": [{"value": value, "label": label} for value, label in CardioSession.Modality.choices],
        })
        return response

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        fields, previous = prepare_creation(request, CardioSession)
        if previous is not None:
            return Response(self.get_serializer(previous).data)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(owner=request.user, **fields)
        return Response(serializer.data, status=201)


@method_decorator(never_cache, name="dispatch")
@method_decorator(csrf_protect, name="dispatch")
class CardioDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = CardioSessionSerializer
    http_method_names = ["get", "put", "delete", "head", "options"]

    def get_queryset(self):
        queryset = CardioSession.objects.filter(owner=self.request.user)
        if self.request.method in ("PUT", "DELETE"):
            return queryset.select_for_update()
        return queryset

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        return super().update(request, *args, **kwargs)

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        self.perform_destroy(self.get_object())
        return Response({"detail": "Registro excluído."})
