from django.db.models import Prefetch
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import SessionExercise, WorkoutSession
from .session_serializers import EndSessionSerializer, ProgressSerializer, SessionSerializer, SessionSummarySerializer, StartSessionSerializer
from .session_services import end_session, save_progress, start_session
from .performance import last_performances
from .pagination import ProgressPagination


def own_sessions(user):
    return WorkoutSession.objects.filter(owner=user).prefetch_related(Prefetch(
        "exercises", queryset=SessionExercise.objects.select_related("source_exercise").prefetch_related("sets"),
    ))


def session_response(user, pk, status=200):
    return Response(SessionSerializer(own_sessions(user).get(pk=pk)).data, status=status)


@method_decorator(never_cache, name="dispatch")
@method_decorator(csrf_protect, name="dispatch")
class SessionListView(APIView):
    def get(self, request):
        # Histórico contém somente concluídos; detalhes são consultados ao abrir.
        sessions = WorkoutSession.objects.filter(owner=request.user, status=WorkoutSession.Status.COMPLETED).order_by("-ended_at", "-id")
        paginator = ProgressPagination()
        page = paginator.paginate_queryset(sessions, request, view=self)
        return paginator.get_paginated_response(SessionSummarySerializer(page, many=True).data)

    def post(self, request):
        serializer = StartSessionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        session, created = start_session(request.user, **serializer.validated_data)
        return session_response(request.user, session.pk, status=201 if created else 200)


@method_decorator(never_cache, name="dispatch")
@method_decorator(csrf_protect, name="dispatch")
class CurrentSessionView(APIView):
    def get(self, request):
        session = own_sessions(request.user).filter(status=WorkoutSession.Status.IN_PROGRESS).first()
        return Response({"session": SessionSerializer(session).data if session else None})


@method_decorator(never_cache, name="dispatch")
@method_decorator(csrf_protect, name="dispatch")
class SessionDetailView(APIView):
    def get(self, request, pk):
        session = get_object_or_404(own_sessions(request.user), pk=pk)
        return Response(SessionSerializer(session).data)

    def put(self, request, pk):
        serializer = ProgressSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        session = save_progress(request.user, pk, serializer.validated_data)
        return session_response(request.user, session.pk)

    def post(self, request, pk):
        serializer = EndSessionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        session = end_session(request.user, pk, serializer.validated_data)
        return session_response(request.user, session.pk)


@method_decorator(never_cache, name="dispatch")
@method_decorator(csrf_protect, name="dispatch")
class LastPerformanceView(APIView):
    def get(self, request, pk):
        # Não carregar as séries atuais: são independentes da consulta histórica.
        session = get_object_or_404(WorkoutSession.objects.filter(owner=request.user), pk=pk)
        return Response({"references": last_performances(request.user, session)})
