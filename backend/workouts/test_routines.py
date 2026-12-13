from datetime import date, datetime, timedelta, timezone
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from exercises.models import Exercise
from .models import WeeklyRoutine, WeeklyRoutineDay, Workout, WorkoutExercise, WorkoutSession


class WeeklyRoutineTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(email="week@example.test")
        cls.other = get_user_model().objects.create_user(email="other@example.test")
        cls.push = Workout.objects.create(owner=cls.user, name="Push")
        cls.pull = Workout.objects.create(owner=cls.user, name="Pull")
        cls.foreign = Workout.objects.create(owner=cls.other, name="Privada")
        press = Exercise.objects.create(name="Supino", muscle_group="chest", equipment="barbell")
        row = Exercise.objects.create(name="Remada", muscle_group="back", equipment="dumbbell")
        WorkoutExercise.objects.create(workout=cls.push, exercise=press, position=1, sets=3, repetitions_min=8, repetitions_max=12)
        WorkoutExercise.objects.create(workout=cls.pull, exercise=row, position=1, sets=2, repetitions_min=6, repetitions_max=10)

    def setUp(self):
        self.url = reverse("workouts:routine")
        self.client = APIClient(enforce_csrf_checks=True)
        self.client.force_login(self.user)
        self.days = [self.push.pk, self.pull.pk, None, None, self.push.pk, None, None]
        self.data = {"name": "PPL – Upper/Lower", "days": self.days}

    def write(self, method, url, data):
        token = self.client.get(reverse("accounts:csrf")).json()["csrfToken"]
        return getattr(self.client, method)(url, data, format="json", HTTP_X_CSRFTOKEN=token)

    def test_week_is_persisted_monday_first_and_rest_is_null(self):
        with patch("django.utils.timezone.now", return_value=datetime(2026, 11, 24, 1, tzinfo=timezone.utc)):
            empty = self.client.get(self.url).json()
            self.assertIsNone(empty["routine"])
            self.assertEqual(empty["today"], 1)
            self.assertEqual(empty["sessions"], [None] * 7)
            result = self.write("put", self.url, {**self.data, "name": "  PPL – Upper/Lower  "})
            self.assertEqual(result.status_code, 200)
            self.assertEqual(result.json()["routine"], self.data)
            self.assertEqual(result.json()["dates"], [f"2026-11-{day}" for day in range(23, 30)])
            response = self.client.get(self.url)
            self.assertEqual(response.json(), result.json())
            self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(WeeklyRoutineDay.objects.count(), 3)
        self.assertEqual(self.write("put", self.url, {"name": "Descanso", "days": [None] * 7}).status_code, 200)
        self.assertEqual(WeeklyRoutine.objects.count(), 1)
        self.assertFalse(WeeklyRoutineDay.objects.exists())

    def test_auth_csrf_and_other_accounts(self):
        self.assertEqual(APIClient().get(self.url).status_code, 403)
        self.assertEqual(self.client.put(self.url, self.data, format="json").status_code, 403)
        self.assertEqual(self.write("put", self.url, self.data).status_code, 200)
        self.client.force_login(self.other)
        self.assertIsNone(self.client.get(self.url).json()["routine"])
        self.assertEqual(self.write("put", self.url, self.data).status_code, 400)
        self.assertFalse(WeeklyRoutine.objects.filter(owner=self.other).exists())

    def test_validation_and_failed_transaction_preserve_the_entire_week(self):
        self.assertEqual(self.write("put", self.url, self.data).status_code, 200)
        for invalid in [
            {**self.data, "days": self.days[:-1]},
            {**self.data, "days": [0] * 7},
            {**self.data, "days": [self.foreign.pk] * 7},
            {**self.data, "name": "   "},
            {**self.data, "owner": self.other.pk},
        ]:
            self.assertEqual(self.write("put", self.url, invalid).status_code, 400)
        with patch.object(WeeklyRoutineDay.objects, "bulk_create", side_effect=RuntimeError("falha de teste")):
            failed = self.write("put", self.url, {"name": "Mudança", "days": [self.push.pk] * 7})
            self.assertEqual(failed.status_code, 500)
        self.assertEqual(self.client.get(self.url).json()["routine"], self.data)

    def test_start_uses_selected_workout_and_edit_preserves_session_and_progress(self):
        self.assertEqual(self.write("put", self.url, self.data).status_code, 200)
        workout_id = self.client.get(self.url).json()["routine"]["days"][1]
        response = self.write("post", reverse("workouts:sessions"), {"workout_id": workout_id, "start_key": str(uuid4())})
        self.assertEqual(response.status_code, 201, response.data)
        session = response.json()
        self.assertEqual(session["workout_name"], "Pull")
        self.assertEqual([item["exercise_name"] for item in session["exercises"]], ["Remada"])
        detail = reverse("workouts:session-detail", args=[session["id"]])
        logged_set = {"id": session["exercises"][0]["sets"][0]["id"], "load_kg": "10", "repetitions": 8, "completed": True}
        saved = self.write("put", detail, {"revision": session["revision"], "sets": [logged_set]})
        self.assertEqual(saved.status_code, 200, saved.data)
        result = self.write("post", detail, {"revision": saved.json()["revision"], "action": "completed"})
        self.assertEqual(result.status_code, 200, result.data)
        self.assertEqual(self.write("put", self.url, {"name": "Outra semana", "days": [None] * 7}).status_code, 200)
        self.assertEqual(self.client.get(detail).json(), result.json())
        history = self.client.get(reverse("workouts:workout-progress", args=[workout_id])).json()
        self.assertTrue(any(session["id"] == result.json()["id"] for week in history["weeks"] for session in week["sessions"]))

    def test_archiving_keeps_link_and_deleting_restores_rest_for_linked_days(self):
        self.assertEqual(self.write("put", self.url, self.data).status_code, 200)
        detail = reverse("workouts:detail", args=[self.push.pk])
        self.assertEqual(self.write("patch", detail, {"is_active": False}).status_code, 200)
        self.assertEqual(self.client.get(self.url).json()["routine"]["days"], self.days)
        self.assertEqual(self.write("delete", detail, {}).status_code, 200)
        self.assertEqual(self.client.get(self.url).json()["routine"]["days"], [None, self.pull.pk, None, None, None, None, None])

    def test_multiple_routines_survive_relogin_and_preserve_history(self):
        url = reverse("workouts:routines")
        self.assertEqual(self.write("put", self.url, self.data).status_code, 200)
        original = self.client.get(url).json()["routine"]["id"]
        detail = reverse("workouts:routine-detail", args=[original])
        alternate_days = [self.push.pk, self.pull.pk, None, self.push.pk, self.pull.pk, None, None]
        past = datetime(2026, 12, 1, 13, tzinfo=timezone.utc)
        history = self.create_session(self.pull, past, past + timedelta(minutes=30))
        self.assertEqual(self.write("patch", detail, {"is_active": False}).json()["archived"][0]["days"], self.days)
        self.assertEqual(self.write("post", url, {"name": "Upper/Lower 2×", "days": alternate_days}).status_code, 201)
        self.client.logout()
        self.client.force_login(self.user)
        state = self.client.get(url).json()
        replacement = state["routine"]["id"]
        self.assertEqual(state["routine"]["days"], alternate_days)
        self.assertEqual(state["archived"][0]["id"], original)
        state = self.write("patch", detail, {"is_active": True}).json()
        self.assertEqual(state["routine"]["id"], original)
        self.assertEqual(state["archived"][0]["id"], replacement)
        self.assertEqual(self.write("delete", detail, {}).status_code, 200)
        self.assertFalse(WeeklyRoutineDay.objects.filter(routine_id=original).exists())
        self.assertTrue(Workout.objects.filter(pk=self.pull.pk).exists())
        self.assertTrue(WorkoutSession.objects.filter(pk=history, source_workout=self.pull).exists())

    def test_management_checks_owner_csrf_and_rolls_back_activation(self):
        url = reverse("workouts:routines")
        first = self.write("post", url, self.data)
        self.assertEqual(first.status_code, 201)
        plan = first.json()["routine"]
        with patch.object(WeeklyRoutineDay.objects, "bulk_create", side_effect=RuntimeError("falha de teste")):
            self.assertEqual(self.write("post", url, {**self.data, "name": "Nova"}).status_code, 500)
        self.assertEqual(self.client.get(url).json()["routine"], plan)
        second = self.write("post", url, {**self.data, "name": "Nova"}).json()
        self.assertEqual(second["archived"][0], {**plan, "is_active": False})
        detail = reverse("workouts:routine-detail", args=[plan["id"]])
        self.assertEqual(self.client.patch(detail, {"is_active": True}, format="json").status_code, 403)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(url).json()["archived"], [])
        for method, data in (("patch", {"is_active": True}), ("put", self.data), ("delete", {})):
            self.assertEqual(self.write(method, detail, data).status_code, 404)

    def create_session(self, workout, started_at, ended_at=None, status="completed", owner=None):
        session = WorkoutSession.objects.create(
            owner=owner or self.user, source_workout=workout, workout_name=workout.name, start_key=uuid4(),
        )
        WorkoutSession.objects.filter(pk=session.pk).update(started_at=started_at, ended_at=ended_at, status=status)
        return session.pk

    def test_uses_saved_sessions_for_the_same_date_workout_and_owner(self):
        with patch("workouts.routine_views.timezone.localdate", return_value=date(2026, 12, 1)):
            saved = self.write("put", self.url, self.data).json()
            self.assertEqual(saved["today"], 2)
            self.assertEqual(saved["sessions"], [None] * 7)
            start = datetime(2026, 12, 1, 2, 40, tzinfo=timezone.utc)  # Segunda 23h40 em São Paulo.
            self.create_session(self.pull, start, start + timedelta(minutes=5))
            # O início foi na segunda, mas o histórico mostra a conclusão na terça.
            completed = self.create_session(self.pull, start, start + timedelta(minutes=35))
            self.create_session(self.pull, start, start + timedelta(minutes=40), status="cancelled")
            same_name = Workout.objects.create(owner=self.user, name=self.pull.name)
            self.create_session(same_name, start, start + timedelta(minutes=45))
            self.create_session(self.pull, start, start + timedelta(minutes=50), owner=self.other)
            self.assertEqual(self.client.get(self.url).json()["sessions"], [
                None, {"id": completed, "status": "completed"}, None, None, None, None, None,
            ])
            ongoing = self.create_session(self.pull, start + timedelta(hours=3), status="in_progress")
            self.assertEqual(self.client.get(self.url).json()["sessions"][1], {"id": ongoing, "status": "in_progress"})

    def test_completed_tuesday_survives_new_login_and_does_not_block_next_week(self):
        first_tuesday = date(2026, 12, 1)
        start = datetime(2026, 12, 1, 13, tzinfo=timezone.utc)
        with patch("workouts.routine_views.timezone.localdate", return_value=first_tuesday):
            self.assertEqual(self.write("put", self.url, self.data).status_code, 200)
            self.create_session(self.pull, start, start + timedelta(minutes=20))
            latest = self.create_session(self.pull, start, start + timedelta(minutes=35))
            self.client.logout()
            self.client.force_login(self.user)
            self.assertEqual(self.client.get(self.url).json()["sessions"][1], {"id": latest, "status": "completed"})
            summary = self.client.get(reverse("workouts:session-detail", args=[latest]))
            self.assertEqual(summary.json()["source_workout"], self.pull.pk)
        with patch("workouts.routine_views.timezone.localdate", return_value=first_tuesday + timedelta(weeks=1)):
            response = self.client.get(self.url).json()
            self.assertEqual(response["dates"][1], "2026-12-08")
            self.assertIsNone(response["sessions"][1])
            started = self.write("post", reverse("workouts:sessions"), {"workout_id": self.pull.pk, "start_key": str(uuid4())})
            self.assertEqual(started.status_code, 201, started.data)
            self.assertEqual(started.json()["workout_name"], "Pull")
