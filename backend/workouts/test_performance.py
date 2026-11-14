import uuid
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from exercises.models import Exercise
from .models import SessionExercise, SessionSet, WorkoutSession
from .performance import last_performances


class LastPerformanceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(email="referencia@example.com")
        cls.other = get_user_model().objects.create_user(email="outra-referencia@example.com")
        cls.exercise = Exercise.objects.create(name="Supino", muscle_group="chest", equipment="barbell")
        cls.variant = Exercise.objects.create(name="Supino", muscle_group="chest", equipment="dumbbell")
        cls.current = WorkoutSession.objects.create(owner=cls.user, start_key=uuid.uuid4(), workout_name="Atual")
        cls.current_item = cls.item(cls.current, cls.exercise)

    @staticmethod
    def item(session, source, position=1, values=()):
        item = SessionExercise.objects.create(
            session=session, source_exercise=source, exercise_name=source.name if source else "Sem origem",
            muscle_group="chest", muscle_group_label="Peito", equipment="barbell", equipment_label="Barra",
            position=position, planned_sets=3, repetitions_min=8, repetitions_max=12,
        )
        for index, (load, reps, completed) in enumerate(values, start=1):
            SessionSet.objects.create(session_exercise=item, position=index, load_kg=load, repetitions=reps, completed=completed)
        return item

    def setUp(self):
        self.client = APIClient(enforce_csrf_checks=True)
        self.client.force_login(self.user)
        self.url = reverse("workouts:last-performance", args=[self.current.pk])

    def history(self, days=1, owner=None, status="completed", source=None, values=(("12.500", 8, True),)):
        # Criar com fim válido antes de ajustar datas de fixtures, sem violar CHECK.
        session = WorkoutSession.objects.create(owner=owner or self.user, start_key=uuid.uuid4(), workout_name="Anterior",
                                                status=status, ended_at=timezone.now() + timedelta(seconds=10))
        end = self.current.started_at - timedelta(days=days)
        WorkoutSession.objects.filter(pk=session.pk).update(started_at=end - timedelta(hours=1), ended_at=end)
        session.refresh_from_db()
        return session, self.item(session, source or self.exercise, values=values)

    def references(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200, response.data)
        return {item["source_exercise_id"]: item["last_performance"] for item in response.json()["references"]}

    def test_no_history_returns_explicit_null_and_source_id_in_session(self):
        self.assertEqual(self.references(), {self.exercise.pk: None})
        response = self.client.get(reverse("workouts:session-detail", args=[self.current.pk]))
        self.assertEqual(response.json()["exercises"][0]["source_exercise"], self.exercise.pk)
        self.assertIn("no-store", self.client.get(self.url)["Cache-Control"])

    def test_latest_qualifying_execution_with_only_performed_sets(self):
        self.history(days=4)
        chosen, _ = self.history(days=2, values=(("0.000", 10, True), ("99.999", 12, False), ("12.125", 6, True)))
        # Concluiu outro exercício: não esconder a execução anterior deste ID.
        recent, _ = self.history(days=1, values=(("70", 12, False), (None, None, False)))
        self.item(recent, self.variant, position=2, values=(("10", 10, True),))
        result = self.references()[self.exercise.pk]
        self.assertEqual(result["session_id"], chosen.pk)
        self.assertEqual(result["ended_at"], chosen.ended_at.isoformat())
        self.assertEqual([(s["position"], s["load_kg"], s["repetitions"]) for s in result["occurrences"][0]["sets"]], [(1, "0.000", 10), (3, "12.125", 6)])

    def test_cancelled_and_in_progress_are_not_references(self):
        self.history(status="cancelled")
        SessionSet.objects.create(session_exercise=self.current_item, position=1, load_kg="50", repetitions=12, completed=True)
        self.assertEqual(self.references(), {self.exercise.pk: None})

    def test_session_with_only_unmarked_values_or_no_sets_is_not_reference(self):
        self.history(values=(("25", 8, False),))
        self.history(values=())
        self.assertEqual(self.references(), {self.exercise.pk: None})

    def test_other_users_history_cannot_be_used(self):
        own, _ = self.history(days=2)
        self.history(days=1, owner=self.other, values=(("99", 20, True),))
        self.assertEqual(self.references()[self.exercise.pk]["session_id"], own.pk)
        other_client = APIClient(enforce_csrf_checks=True)
        other_client.force_login(self.other)
        self.assertEqual(other_client.get(self.url).status_code, 404)

    def test_same_name_with_different_ids_and_equipment_are_not_mixed(self):
        self.history(source=self.variant)
        self.assertEqual(self.references(), {self.exercise.pk: None})
        self.item(self.current, self.variant, position=2)
        result = self.references()
        self.assertIsNone(result[self.exercise.pk])
        self.assertIsNotNone(result[self.variant.pk])

    def test_name_changes_do_not_break_origin_identity(self):
        chosen, previous = self.history()
        self.exercise.name = "Supino com barra renomeado"
        self.exercise.save()
        self.current_item.exercise_name = self.exercise.name
        self.current_item.save()
        self.assertNotEqual(previous.exercise_name, self.current_item.exercise_name)
        self.assertEqual(self.references()[self.exercise.pk]["session_id"], chosen.pk)

    def test_inactive_catalog_origin_still_has_history(self):
        chosen, _ = self.history()
        self.exercise.is_active = False
        self.exercise.save()
        self.assertEqual(self.references()[self.exercise.pk]["session_id"], chosen.pk)

    def test_missing_source_has_no_name_fallback(self):
        self.history()
        self.current_item.source_exercise = None
        self.current_item.save()
        self.assertEqual(self.references(), {})
        detail = self.client.get(reverse("workouts:session-detail", args=[self.current.pk])).json()
        self.assertIsNone(detail["exercises"][0]["source_exercise"])

    def test_history_with_missing_origin_does_not_match_by_name(self):
        _, previous = self.history()
        previous.source_exercise = None
        previous.save()
        self.assertEqual(self.references(), {self.exercise.pk: None})

    def test_repeated_current_origin_is_returned_once_and_historical_occurrences_remain_separate(self):
        previous, _ = self.history(values=(("10", 8, True),))
        self.item(previous, self.exercise, position=4, values=(("20", 6, True),))
        self.item(previous, self.exercise, position=5, values=(("30", 4, False),))
        self.item(self.current, self.exercise, position=2)
        result = self.references()
        self.assertEqual(len(result), 1)
        occurrences = result[self.exercise.pk]["occurrences"]
        self.assertEqual([item["position"] for item in occurrences], [1, 4])
        self.assertEqual([item["sets"][0]["load_kg"] for item in occurrences], ["10.000", "20.000"])

    def test_each_origin_can_select_a_different_previous_session(self):
        self.item(self.current, self.variant, position=2)
        first, _ = self.history(days=2)
        second, _ = self.history(days=1, source=self.variant)
        result = self.references()
        self.assertEqual(result[self.exercise.pk]["session_id"], first.pk)
        self.assertEqual(result[self.variant.pk]["session_id"], second.pk)

    def test_completion_order_cutoff_and_deterministic_ties(self):
        first, _ = self.history(days=3)
        chosen, _ = self.history(days=1)
        # Um início antigo com conclusão recente ainda é o último concluído.
        WorkoutSession.objects.filter(pk=chosen.pk).update(started_at=first.started_at - timedelta(days=1))
        future, _ = self.history(days=-1)
        self.assertEqual(self.references()[self.exercise.pk]["session_id"], chosen.pk)
        WorkoutSession.objects.filter(pk=future.pk).update(started_at=chosen.started_at, ended_at=chosen.ended_at)
        self.assertEqual(self.references()[self.exercise.pk]["session_id"], future.pk)

    def test_current_session_excluded_even_if_completed_at_its_start(self):
        chosen, _ = self.history()
        SessionSet.objects.create(session_exercise=self.current_item, position=1, load_kg="50", repetitions=12, completed=True)
        WorkoutSession.objects.filter(pk=self.current.pk).update(status="completed", ended_at=self.current.started_at)
        self.assertEqual(self.references()[self.exercise.pk]["session_id"], chosen.pk)

    def test_read_does_not_modify_history_current_session_or_catalog(self):
        self.history()
        models = (Exercise, WorkoutSession, SessionExercise, SessionSet)
        before = [list(model.objects.order_by("pk").values()) for model in models]
        self.references()
        self.assertEqual(before, [list(model.objects.order_by("pk").values()) for model in models])

    def test_anonymous_missing_and_read_only_api(self):
        self.assertEqual(APIClient(enforce_csrf_checks=True).get(self.url).status_code, 403)
        self.assertEqual(self.client.get(reverse("workouts:last-performance", args=[999999])).status_code, 404)
        token = self.client.get(reverse("accounts:csrf")).json()["csrfToken"]
        for method in ("post", "put", "patch", "delete"):
            self.assertEqual(getattr(self.client, method)(self.url, {}, format="json", HTTP_X_CSRFTOKEN=token).status_code, 405)

    def test_constant_query_count_for_one_or_many_exercises(self):
        previous, _ = self.history()
        # 4 consultas de dados: alvo, origens, execuções anteriores, séries.
        # Mais 2 consultas para autenticação normal por sessão.
        with self.assertNumQueries(6):
            self.assertEqual(self.client.get(self.url).status_code, 200)
        for index in range(2, 14):
            source = Exercise.objects.create(name=f"Exercício {index}", muscle_group="chest", equipment="machine")
            self.item(self.current, source, position=index)
            self.item(previous, source, position=index, values=(("10", 8, True),))
        with self.assertNumQueries(6):
            result = self.client.get(self.url)
            self.assertEqual(len(result.json()["references"]), 13)

    def test_three_service_queries_even_with_repeated_origins(self):
        self.history()
        for position in range(2, 8):
            self.item(self.current, self.exercise, position=position)
        with self.assertNumQueries(3):
            self.assertEqual(len(last_performances(self.user, self.current)), 1)
