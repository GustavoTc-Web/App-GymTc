from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest.mock import patch
import uuid

from django.contrib.auth import get_user_model
from django.db import close_old_connections
from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from challenges.models import GroupActivity, GroupMembership, PrivateGroup
from exercises.models import Exercise
from .models import SessionExercise, SessionSet, Workout, WorkoutExercise, WorkoutSession


class ProgressDeletionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(email="progress@example.com", first_name="Ágata")
        cls.other = get_user_model().objects.create_user(email="progress-other@example.com")
        cls.exercise = Exercise.objects.create(name="Nome igual", muscle_group="chest", equipment="dumbbell")
        cls.variation = Exercise.objects.create(name="Nome igual", muscle_group="chest", equipment="barbell")
        cls.workout = Workout.objects.create(owner=cls.user, name="Ficha a excluir")
        WorkoutExercise.objects.create(workout=cls.workout, exercise=cls.exercise, position=1, sets=1, repetitions_min=8, repetitions_max=12)

    def setUp(self):
        self.client = self.client_for(self.user)

    def client_for(self, user=None):
        client = APIClient(enforce_csrf_checks=True)
        if user: client.force_login(user)
        return client

    def write(self, method, url, data=None, client=None):
        client = client or self.client
        token = client.get(reverse("accounts:csrf")).json()["csrfToken"]
        return getattr(client, method)(url, data or {}, format="json", HTTP_X_CSRFTOKEN=token)

    def session(self, exercise=None, user=None, status="completed", completed=True):
        session = WorkoutSession.objects.create(owner=user or self.user, source_workout=self.workout, workout_name="Cópia histórica", start_key=uuid.uuid4(), status=status, ended_at=None if status == "in_progress" else timezone.now()+timedelta(seconds=1))
        item = SessionExercise.objects.create(session=session, source_exercise=exercise or self.exercise, exercise_name="Nome no dia", muscle_group="chest", muscle_group_label="Peito", equipment="dumbbell", equipment_label="Halteres", position=1, planned_sets=2, repetitions_min=8, repetitions_max=12)
        SessionSet.objects.create(session_exercise=item, position=1, load_kg="8.500", repetitions=10, completed=completed)
        SessionSet.objects.create(session_exercise=item, position=2, load_kg="9.000", repetitions=9, completed=False)
        return session, item

    def records(self, origin=None, client=None):
        return (client or self.client).get(reverse("workouts:exercise-progress"), {"origin": origin or self.exercise.pk})

    def test_origins_and_progress_empty(self):
        self.assertEqual(self.client.get(reverse("workouts:progress-origins")).json(), {"origins": [], "has_removed_origins": False})
        self.assertEqual(self.records().data["count"], 0)

    def test_completed_sessions_and_performed_series_only(self):
        self.session(status="cancelled")
        self.session(status="in_progress")
        self.session(completed=False)
        session, item = self.session()
        result = self.records().json()
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["results"][0]["sets"], [{"position": 1, "load_kg": "8.500", "repetitions": 10}])
        self.assertEqual(result["results"][0]["id"], item.pk)

    def test_same_names_distinct_ids_rename_and_inactive_origin(self):
        _, first = self.session()
        self.session(self.variation)
        self.exercise.name = "Renomeado"; self.exercise.is_active = False; self.exercise.save()
        options = self.client.get(reverse("workouts:progress-origins")).data["origins"]
        self.assertEqual({option["id"] for option in options}, {self.exercise.pk, self.variation.pk})
        choice = next(option for option in options if option["id"] == self.exercise.pk)
        self.assertEqual((choice["name"], choice["equipment_label"], choice["is_active"]), ("Renomeado", "Halteres", False))
        rows = self.records().data["results"]
        self.assertEqual([row["id"] for row in rows], [first.pk])
        self.assertEqual(rows[0]["exercise_name"], "Nome no dia")

    def test_removed_origins_are_separate_occurrences_never_merged_by_name(self):
        _, first = self.session(self.variation)
        _, second = self.session(self.variation)
        self.variation.delete()
        self.assertTrue(self.client.get(reverse("workouts:progress-origins")).data["has_removed_origins"])
        result = self.records("removed").data
        self.assertEqual(result["count"], 2)
        self.assertEqual({row["id"] for row in result["results"]}, {first.pk, second.pk})
        self.assertTrue(all(row["source_exercise_id"] is None for row in result["results"]))

    def test_repeated_exercise_preserves_occurrence_and_series_positions(self):
        session, first = self.session()
        second = SessionExercise.objects.create(session=session, source_exercise=self.exercise, exercise_name=first.exercise_name, muscle_group=first.muscle_group, muscle_group_label=first.muscle_group_label, equipment=first.equipment, equipment_label=first.equipment_label, position=3, planned_sets=1, repetitions_min=8, repetitions_max=12)
        SessionSet.objects.create(session_exercise=second, position=2, load_kg="10.000", repetitions=8, completed=True)
        rows = self.records().data["results"]
        self.assertEqual([row["position"] for row in rows], [1, 3])
        self.assertEqual(rows[1]["sets"][0]["position"], 2)

    def test_progress_is_private_readonly_and_invalid_origin_rejected(self):
        self.session()
        outsider = self.client_for(self.other)
        self.assertEqual(self.records(client=outsider).data["count"], 0)
        self.assertEqual(outsider.get(reverse("workouts:progress-origins")).data["origins"], [])
        for name in ["progress-origins", "exercise-progress"]:
            url = reverse(f"workouts:{name}")
            self.assertEqual(self.client_for().get(url).status_code, 403)
            self.assertEqual(self.write("post", url).status_code, 405)
        for origin in ["", "invalid", "0", "-1", "9"*30]:
            self.assertEqual(self.client.get(reverse("workouts:exercise-progress"), {"origin": origin}).status_code, 400)

    def test_progress_pagination_query_count_and_no_mutation(self):
        for _ in range(21): self.session()
        before = list(SessionSet.objects.order_by("pk").values())
        with self.assertNumQueries(5):
            result = self.records()
        self.assertEqual(result.data["count"], 21)
        self.assertEqual(len(result.data["results"]), 20)
        second = self.client.get(reverse("workouts:exercise-progress"), {"origin": self.exercise.pk, "page": 2})
        self.assertEqual(len(second.data["results"]), 1)
        self.assertEqual(list(SessionSet.objects.order_by("pk").values()), before)

    def test_sessions_are_paginated_compact_without_loading_series(self):
        for _ in range(21): self.session()
        with self.assertNumQueries(4):
            response = self.client.get(reverse("workouts:sessions"))
        self.assertEqual(response.data["count"], 21)
        self.assertEqual(len(response.data["results"]), 20)
        self.assertNotIn("exercises", response.data["results"][0])
        self.assertEqual(len(self.client.get(reverse("workouts:sessions"), {"page": 2}).data["results"]), 1)

    def test_delete_preserves_history_progress_and_shares(self):
        session, item = self.session()
        group = PrivateGroup.objects.create(owner=self.user, name="Amigos")
        GroupMembership.objects.create(group=group, user=self.user)
        activity = GroupActivity.objects.create(group=group, user=self.user, session=session, completed_at=session.ended_at, display_name="Ágata")
        before = list(SessionSet.objects.order_by("pk").values())
        response = self.write("delete", reverse("workouts:detail", args=[self.workout.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Workout.objects.filter(pk=self.workout.pk).exists())
        self.assertFalse(WorkoutExercise.objects.filter(workout_id=self.workout.pk).exists())
        session.refresh_from_db()
        self.assertIsNone(session.source_workout_id)
        self.assertEqual(session.workout_name, "Cópia histórica")
        self.assertTrue(SessionExercise.objects.filter(pk=item.pk).exists())
        self.assertEqual(list(SessionSet.objects.order_by("pk").values()), before)
        self.assertTrue(GroupActivity.objects.filter(pk=activity.pk).exists())
        self.assertEqual(self.records().data["count"], 1)

    def test_delete_in_progress_blocked_and_can_resume(self):
        session, _ = self.session(status="in_progress")
        response = self.write("delete", reverse("workouts:detail", args=[self.workout.pk]))
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.data["code"], "workout_in_progress")
        self.assertEqual(self.client.get(reverse("workouts:current-session")).data["session"]["id"], session.pk)
        self.assertTrue(Workout.objects.filter(pk=self.workout.pk).exists())

    def test_delete_own_only_real_csrf_and_no_payload_target(self):
        url = reverse("workouts:detail", args=[self.workout.pk])
        self.assertEqual(self.client.delete(url).status_code, 403)
        self.assertEqual(self.write("delete", url, client=self.client_for()).status_code, 403)
        self.assertEqual(self.write("delete", url, client=self.client_for(self.other)).status_code, 404)
        self.assertEqual(self.write("delete", url, {"owner": self.other.pk}).status_code, 400)
        self.assertTrue(Workout.objects.filter(pk=self.workout.pk).exists())

    def test_delete_failure_rolls_back_plan_items_and_session_reference(self):
        session, _ = self.session()
        original_delete = Workout.delete
        def fail_after_delete(workout):
            original_delete(workout)
            raise RuntimeError("falha simulada")
        with patch.object(Workout, "delete", fail_after_delete):
            result = self.write("delete", reverse("workouts:detail", args=[self.workout.pk]))
        self.assertEqual(result.status_code, 500)
        self.assertTrue(Workout.objects.filter(pk=self.workout.pk).exists())
        self.assertEqual(WorkoutExercise.objects.filter(workout=self.workout).count(), 1)
        session.refresh_from_db()
        self.assertEqual(session.source_workout_id, self.workout.pk)


class ConcurrentDeleteStartTests(TransactionTestCase):
    def test_start_and_delete_cannot_orphan_an_in_progress_session(self):
        user = get_user_model().objects.create_user(email="delete-race@example.com")
        exercise = Exercise.objects.create(name="Teste", muscle_group="chest", equipment="barbell")
        workout = Workout.objects.create(owner=user, name="Concorrência")
        WorkoutExercise.objects.create(workout=workout, exercise=exercise, position=1, sets=1, repetitions_min=8, repetitions_max=12)
        barrier = Barrier(2)
        def request(kind):
            close_old_connections()
            try:
                client = APIClient(enforce_csrf_checks=True)
                client.force_login(get_user_model().objects.get(pk=user.pk))
                token = client.get(reverse("accounts:csrf")).json()["csrfToken"]
                barrier.wait(timeout=10)
                if kind == "delete": return client.delete(reverse("workouts:detail", args=[workout.pk]), {}, format="json", HTTP_X_CSRFTOKEN=token).status_code
                return client.post(reverse("workouts:sessions"), {"workout_id": workout.pk, "start_key": str(uuid.uuid4())}, format="json", HTTP_X_CSRFTOKEN=token).status_code
            finally: close_old_connections()
        with ThreadPoolExecutor(max_workers=2) as pool:
            start = pool.submit(request, "start"); deletion = pool.submit(request, "delete")
            outcome = (start.result(timeout=20), deletion.result(timeout=20))
        self.assertIn(outcome, [(201, 409), (404, 200)])
        self.assertFalse(WorkoutSession.objects.filter(status="in_progress", source_workout__isnull=True).exists())
