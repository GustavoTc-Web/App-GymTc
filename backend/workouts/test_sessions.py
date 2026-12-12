import uuid
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import IntegrityError, close_old_connections, transaction
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from exercises.models import Exercise
from .models import SessionExercise, SessionSet, Workout, WorkoutExercise, WorkoutSession
from .session_services import end_session, save_progress, start_session


class SessionAPITests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(email="series@example.com", password="Senha_teste_946!", first_name="Ana")
        cls.other = get_user_model().objects.create_user(email="series-outra@example.com", password="Senha_teste_947!")
        cls.exercise = Exercise.objects.create(name="Agachamento", muscle_group="quadriceps", equipment="barbell")
        cls.workout = Workout.objects.create(owner=cls.user, name="Treino original")
        cls.item = WorkoutExercise.objects.create(workout=cls.workout, exercise=cls.exercise, position=1, sets=2, repetitions_min=8, repetitions_max=12)
        cls.foreign = Workout.objects.create(owner=cls.other, name="Ficha privada")
        WorkoutExercise.objects.create(workout=cls.foreign, exercise=cls.exercise, position=1, sets=1, repetitions_min=8, repetitions_max=10)

    def setUp(self):
        self.client = APIClient(enforce_csrf_checks=True)
        self.client.force_login(self.user)
        self.list_url = reverse("workouts:sessions")
        self.current_url = reverse("workouts:current-session")

    def write(self, method, url, data, client=None, **headers):
        client = client or self.client
        token = client.get(reverse("accounts:csrf")).json()["csrfToken"]
        return getattr(client, method)(url, data, format="json", HTTP_X_CSRFTOKEN=token, **headers)

    def start(self, workout=None, key=None):
        return self.write("post", self.list_url, {"workout_id": (workout or self.workout).pk, "start_key": str(key or uuid.uuid4())})

    def started(self):
        response = self.start()
        self.assertEqual(response.status_code, 201, response.data)
        return response.json()

    def detail(self, session):
        return reverse("workouts:session-detail", args=[session["id"]])

    def values(self, session, **changes):
        data = {"id": session["exercises"][0]["sets"][0]["id"], "load_kg": "0", "repetitions": 10, "completed": True}
        data.update(changes)
        return data

    def save(self, session, **changes):
        return self.write("put", self.detail(session), {"revision": session["revision"], "sets": [self.values(session, **changes)]})

    def end(self, session, action="completed"):
        return self.write("post", self.detail(session), {"revision": session["revision"], "action": action})

    def test_start_snapshot_and_blank_series(self):
        session = self.started()
        self.assert_blank_snapshot(session)

    def assert_blank_snapshot(self, session):
        self.assertEqual(session["workout_name"], self.workout.name)
        self.assertEqual(session["status"], "in_progress")
        self.assertIsNone(session["ended_at"])
        self.assertIsNone(session["duration_seconds"])
        exercise = session["exercises"][0]
        self.assertEqual((exercise["position"], exercise["planned_sets"], exercise["repetitions_min"], exercise["repetitions_max"]), (1, 2, 8, 12))
        self.assertEqual(exercise["exercise_name"], "Agachamento")
        self.assertEqual(exercise["equipment_label"], "Barra")
        self.assertEqual([item["position"] for item in exercise["sets"]], [1, 2])
        for item in exercise["sets"]:
            self.assertIsNone(item["load_kg"])
            self.assertIsNone(item["repetitions"])
            self.assertFalse(item["completed"])
        self.assertEqual(self.client.get(self.current_url).json()["session"], session)
        self.assertEqual(self.client.get(self.detail(session)).json(), session)
        self.assertIn("no-store", self.client.get(self.detail(session))["Cache-Control"])

    def test_two_sets_resume_and_become_next_sessions_reference(self):
        session = self.started()
        rows = [
            {"id": row["id"], "load_kg": load, "repetitions": reps, "completed": True}
            for row, (load, reps) in zip(session["exercises"][0]["sets"], [("36.000", 8), ("38.500", 6)], strict=True)
        ]
        saved = self.write("put", self.detail(session), {"revision": session["revision"], "sets": rows})
        self.assertEqual(saved.status_code, 200)
        resumed = self.client.get(self.current_url).json()["session"]
        for expected, actual in zip(rows, resumed["exercises"][0]["sets"], strict=True):
            self.assertEqual(expected, {key: actual[key] for key in expected})
        self.assertEqual(self.end(resumed).status_code, 200)
        following = self.started()
        self.assertNotEqual(following["id"], session["id"])
        self.assert_blank_snapshot(following)
        url = reverse("workouts:last-performance", args=[following["id"]])
        previous = self.client.get(url).json()["references"][0]["last_performance"]
        self.assertEqual(previous["session_id"], session["id"])
        self.assertEqual([(s["position"], s["load_kg"], s["repetitions"]) for s in previous["occurrences"][0]["sets"]],
                         [(1, "36.000", 8), (2, "38.500", 6)])

    def test_snapshot_preserves_order_and_repeated_exercises(self):
        WorkoutExercise.objects.create(workout=self.workout, exercise=self.exercise, position=3, sets=1, repetitions_min=4, repetitions_max=6)
        session = self.started()
        self.assertEqual([item["position"] for item in session["exercises"]], [1, 3])
        self.assertEqual([item["planned_sets"] for item in session["exercises"]], [2, 1])

    def test_cannot_start_foreign_archived_empty_or_missing_workout(self):
        self.assertEqual(self.start(self.foreign).status_code, 404)
        self.workout.is_active = False
        self.workout.save()
        self.assertEqual(self.start().status_code, 400)
        self.workout.is_active = True
        self.workout.save()
        self.workout.items.all().delete()
        self.assertEqual(self.start().status_code, 400)
        self.assertEqual(self.write("post", self.list_url, {"workout_id": 999999, "start_key": str(uuid.uuid4())}).status_code, 404)
        self.assertEqual(WorkoutSession.objects.count(), 0)

    def test_materialization_limit_preserves_existing_plan(self):
        self.item.sets = 2001
        self.item.save()
        self.assertEqual(self.start().status_code, 400)
        self.item.refresh_from_db()
        self.assertEqual(self.item.sets, 2001)
        self.assertEqual(WorkoutSession.objects.count(), 0)

    def test_start_and_end_are_idempotent_even_after_end(self):
        key = uuid.uuid4()
        first = self.start(key=key).json()
        repeat = self.start(key=key)
        self.assertEqual(repeat.status_code, 200)
        self.assertEqual(repeat.json(), first)
        self.assertEqual(self.start().status_code, 409)
        saved = self.save(first).json()
        ended = self.end(saved).json()
        self.assertEqual(self.end(saved).json(), ended)
        self.assertEqual(self.start(key=key).json(), ended)
        self.assertEqual(WorkoutSession.objects.count(), 1)
        self.assertEqual(len(self.client.get(self.list_url).json()["results"]), 1)
        self.assertEqual(self.start().status_code, 201)

    def test_cancel_is_idempotent_and_excluded_from_history(self):
        session = self.started()
        response = self.end(session, "cancelled")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "cancelled")
        self.assertEqual(self.end(session, "cancelled").json(), response.json())
        self.assertEqual(self.client.get(self.list_url).json()["results"], [])
        self.assertIsNone(self.client.get(self.current_url).json()["session"])
        self.assertEqual(self.end(session).status_code, 409)
        self.assertEqual(self.save(session).status_code, 409)

    def test_finish_requires_completed_series_and_preserves_incomplete(self):
        session = self.started()
        self.assertEqual(self.end(session).status_code, 400)
        # Valores preenchidos sem marcação ainda não são realização.
        session = self.save(session, completed=False).json()
        self.assertEqual(self.end(session).status_code, 400)
        session = self.save(session).json()
        response = self.end(session)
        self.assertEqual(response.status_code, 200)
        ended = response.json()
        self.assertIsNotNone(ended["ended_at"])
        self.assertGreaterEqual(ended["duration_seconds"], 0)
        sets = ended["exercises"][0]["sets"]
        self.assertTrue(sets[0]["completed"])
        self.assertFalse(sets[1]["completed"])
        self.assertIsNone(sets[1]["load_kg"])
        self.assertEqual(self.save(ended).status_code, 409)
        self.assertEqual(self.end(ended, "cancelled").status_code, 409)

    def test_zero_decimals_nullable_drafts_and_persistence(self):
        session = self.started()
        for load in ("0", "0.125", "12.500", "99999.999"):
            response = self.save(session, load_kg=load)
            self.assertEqual(response.status_code, 200, response.data)
            session = response.json()
            self.assertEqual(float(session["exercises"][0]["sets"][0]["load_kg"]), float(load))
        session = self.save(session, load_kg=None, repetitions=None, completed=False).json()
        self.assertIsNone(session["exercises"][0]["sets"][0]["load_kg"])
        client = APIClient(enforce_csrf_checks=True)
        # Login real e novo cliente simulam retomada sem estado do React.
        login = self.write("post", reverse("accounts:login"), {"email": self.user.email, "password": "Senha_teste_946!"}, client=client)
        self.assertEqual(login.status_code, 200)
        self.assertEqual(client.get(self.current_url).json()["session"], session)

    def test_invalid_values_rejected_without_partial_write(self):
        session = self.started()
        for field, values in {
            "load_kg": [-1, "NaN", "Infinity", "12.1234", "100000", True, "abc", ""],
            "repetitions": [0, -1, 1.5, 2147483648, True, "abc", ""],
            "completed": [None, "abc"],
        }.items():
            for value in values:
                with self.subTest(field=field, value=value):
                    self.assertEqual(self.save(session, **{field: value}).status_code, 400)
        for field in ("load_kg", "repetitions"):
            self.assertEqual(self.save(session, **{field: None}).status_code, 400)
        self.assertEqual(self.client.get(self.detail(session)).json(), session)

    def test_user_and_parent_isolation_for_all_routes_and_series(self):
        own = self.started()
        foreign, _ = start_session(self.other, self.foreign.pk, uuid.uuid4())
        foreign_set = SessionSet.objects.get(session_exercise__session=foreign)
        foreign_url = reverse("workouts:session-detail", args=[foreign.pk])
        self.assertEqual(self.client.get(foreign_url).status_code, 404)
        self.assertEqual(self.write("put", foreign_url, {"revision": 0, "sets": [self.values(own)]}).status_code, 404)
        self.assertEqual(self.write("post", foreign_url, {"revision": 0, "action": "cancelled"}).status_code, 404)
        self.assertEqual(self.save(own, id=foreign_set.pk).status_code, 400)
        self.assertEqual(self.save(own, id=999999).status_code, 400)
        self.assertEqual(self.client.get(self.current_url).json()["session"]["id"], own["id"])
        own = self.end(own, "cancelled").json()
        second = self.started()
        self.assertEqual(self.save(second, id=own["exercises"][0]["sets"][0]["id"]).status_code, 400)
        foreign_set.load_kg, foreign_set.repetitions, foreign_set.completed = 10, 5, True
        foreign_set.save()
        end_session(self.other, foreign.pk, {"action": "completed", "revision": 0})
        self.assertEqual(self.client.get(self.list_url).json()["results"], [])

    def test_extra_fields_and_duplicate_set_ids_rejected(self):
        self.assertEqual(self.write("post", self.list_url, {"workout_id": self.workout.pk, "start_key": str(uuid.uuid4()), "owner": self.other.pk}).status_code, 400)
        session = self.started()
        self.assertEqual(self.save(session, exercise_id=self.exercise.pk).status_code, 400)
        self.assertEqual(self.write("put", self.detail(session), {"revision": 0, "sets": [self.values(session)] * 2}).status_code, 400)
        self.assertEqual(self.write("post", self.detail(session), {"revision": 0, "action": "in_progress"}).status_code, 400)

    def test_authentication_csrf_and_origin_on_every_write(self):
        session = self.started()
        routes = [("post", self.list_url, {"workout_id": self.workout.pk, "start_key": str(uuid.uuid4())}),
                  ("put", self.detail(session), {"revision": 0, "sets": [self.values(session)]}),
                  ("post", self.detail(session), {"revision": 0, "action": "cancelled"})]
        for method, url, data in routes:
            self.assertEqual(getattr(self.client, method)(url, data, format="json").json()["code"], "csrf_failed")
            self.assertEqual(self.write(method, url, data, HTTP_ORIGIN="https://evil.example").status_code, 403)
        anonymous = APIClient(enforce_csrf_checks=True)
        for url in (self.list_url, self.current_url, self.detail(session)):
            self.assertEqual(anonymous.get(url).json()["code"], "not_authenticated")
        for method, url, data in routes:
            self.assertEqual(self.write(method, url, data, client=anonymous).json()["code"], "not_authenticated")

    def test_history_unchanged_after_edit_archive_and_source_deletion(self):
        session = self.save(self.started()).json()
        ended = self.end(session).json()
        # API real de edição da ficha, inclusive remoção dos itens originais.
        response = self.write("put", reverse("workouts:detail", args=[self.workout.pk]), {
            "name": "Outro nome", "description": "Alterada", "items": [],
        })
        self.assertEqual(response.status_code, 200)
        self.write("patch", reverse("workouts:detail", args=[self.workout.pk]), {"is_active": False})
        self.exercise.name, self.exercise.equipment, self.exercise.is_active = "Nome novo", "machine", False
        self.exercise.save()
        current = self.client.get(self.detail(session)).json()
        self.assertEqual(current["exercises"][0]["demonstration_exercise"]["name"], "Nome novo")
        # Catalog media is live; the historical fields remain independent.
        current["exercises"][0]["demonstration_exercise"] = ended["exercises"][0]["demonstration_exercise"]
        self.assertEqual(current, ended)
        self.workout.delete()
        self.foreign.items.all().delete()
        self.exercise.delete()
        expected = {**ended, "source_workout": None}
        expected["exercises"][0]["demonstration_exercise"] = None
        # A referência viva de origem também fica nula; as cópias não mudam.
        expected["exercises"][0]["source_exercise"] = None
        self.assertEqual(self.client.get(self.detail(session)).json(), expected)
        self.assertEqual(len(self.client.get(self.list_url).json()["results"]), 1)

    def test_stale_revision_rejected_and_identical_retry_does_not_mutate(self):
        initial = self.started()
        saved = self.save(initial).json()
        self.assertEqual(self.save(initial).json(), saved)
        self.assertEqual(self.save(initial, load_kg="30").status_code, 409)
        self.assertEqual(self.end(initial).status_code, 409)
        self.assertEqual(self.client.get(self.detail(saved)).json(), saved)

    def test_start_and_save_roll_back_all_rows_on_database_failure(self):
        with patch("workouts.session_services.SessionSet.objects.bulk_create", side_effect=IntegrityError("simulated")):
            self.assertEqual(self.start().status_code, 500)
        self.assertEqual(WorkoutSession.objects.count(), 0)
        self.assertEqual(SessionExercise.objects.count(), 0)
        session = self.started()
        with patch.object(WorkoutSession, "save", side_effect=IntegrityError("simulated")):
            self.assertEqual(self.save(session).status_code, 500)
        self.assertEqual(self.client.get(self.detail(session)).json(), session)


class SessionTransactionTests(TransactionTestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(email="concorrencia@example.com")
        self.workout = Workout.objects.create(owner=self.user, name="Concorrente")
        self.exercise = Exercise.objects.create(name="Flexão", muscle_group="chest", equipment="bodyweight")
        WorkoutExercise.objects.create(workout=self.workout, exercise=self.exercise, position=1, sets=2, repetitions_min=8, repetitions_max=12)

    def concurrent(self, operation):
        barrier = Barrier(2)
        def run(index):
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                return operation(index)
            finally:
                close_old_connections()
        with ThreadPoolExecutor(max_workers=2) as pool:
            return list(pool.map(run, range(2)))

    def test_simultaneous_start_same_request_creates_one_snapshot(self):
        key = uuid.uuid4()
        results = self.concurrent(lambda _: start_session(self.user, self.workout.pk, key)[0].pk)
        self.assertEqual(results[0], results[1])
        self.assertEqual(WorkoutSession.objects.count(), 1)
        self.assertEqual(SessionExercise.objects.count(), 1)
        self.assertEqual(SessionSet.objects.count(), 2)

    def test_simultaneous_different_start_requests_keep_single_active(self):
        from .session_services import SessionConflict
        def operation(_):
            try:
                return start_session(self.user, self.workout.pk, uuid.uuid4())[0].pk
            except SessionConflict:
                return "conflict"
        results = self.concurrent(operation)
        self.assertEqual(results.count("conflict"), 1)
        self.assertEqual(WorkoutSession.objects.count(), 1)

    def test_simultaneous_finish_and_updates_are_serialized(self):
        session, _ = start_session(self.user, self.workout.pk, uuid.uuid4())
        item = SessionSet.objects.filter(session_exercise__session=session).first()
        data = {"revision": 0, "sets": [{"id": item.pk, "load_kg": 0, "repetitions": 10, "completed": True}]}
        results = self.concurrent(lambda _: save_progress(self.user, session.pk, data).revision)
        self.assertEqual(results, [1, 1])
        results = self.concurrent(lambda _: end_session(self.user, session.pk, {"revision": 1, "action": "completed"}).ended_at)
        self.assertEqual(results[0], results[1])
        session.refresh_from_db()
        self.assertEqual(session.revision, 2)

    def test_database_constraints_protect_state_values_and_positions(self):
        session, _ = start_session(self.user, self.workout.pk, uuid.uuid4())
        for changes in ({"status": "unknown"}, {"status": "completed"}, {"ended_at": timezone.now()}):
            with self.subTest(changes=changes), self.assertRaises(IntegrityError), transaction.atomic():
                WorkoutSession.objects.filter(pk=session.pk).update(**changes)
        with self.assertRaises(IntegrityError), transaction.atomic():
            WorkoutSession.objects.create(owner=self.user, workout_name="Duplicado", start_key=uuid.uuid4())
        item = SessionSet.objects.filter(session_exercise__session=session).first()
        for changes in ({"load_kg": -1}, {"repetitions": 0}, {"completed": True}, {"position": 0}):
            with self.subTest(changes=changes), self.assertRaises(IntegrityError), transaction.atomic():
                SessionSet.objects.filter(pk=item.pk).update(**changes)
        with self.assertRaises(IntegrityError), transaction.atomic():
            SessionSet.objects.create(session_exercise=item.session_exercise, position=item.position)
        with self.assertRaises(IntegrityError), transaction.atomic():
            SessionExercise.objects.filter(pk=item.session_exercise_id).update(repetitions_max=1)

    def test_simultaneous_cancel_and_finish_choose_one_terminal_state(self):
        from .session_services import SessionConflict
        session, _ = start_session(self.user, self.workout.pk, uuid.uuid4())
        SessionSet.objects.filter(session_exercise__session=session).update(load_kg=0, repetitions=10, completed=True)
        def operation(index):
            try:
                return end_session(self.user, session.pk, {"revision": 0, "action": ["completed", "cancelled"][index]}).status
            except SessionConflict:
                return "conflict"
        results = self.concurrent(operation)
        self.assertEqual(results.count("conflict"), 1)
        session.refresh_from_db()
        self.assertIn(session.status, results)
        self.assertIsNotNone(session.ended_at)

    def test_additive_migration_preserves_populated_existing_tables(self):
        previous = [("workouts", "0001_initial")]
        with_sessions = [("workouts", "0002_workoutsession_sessionexercise_sessionset_and_more")]
        executor = MigrationExecutor(connection)
        latest = executor.loader.graph.leaf_nodes()
        try:
            executor.migrate(previous)
            names = [("accounts", "User"), ("exercises", "Exercise"), ("workouts", "Workout"), ("workouts", "WorkoutExercise")]
            def rows(targets):
                registry = executor.loader.project_state(targets).apps
                return [list(registry.get_model(*name).objects.order_by("pk").values()) for name in names]
            before = rows(previous)
            self.assertTrue(all(before))  # Todas as tabelas antigas contêm fixtures.
            executor = MigrationExecutor(connection)
            executor.migrate(with_sessions)
            self.assertEqual(before, rows(with_sessions))
            self.assertEqual(WorkoutSession.objects.count(), 0)
        finally:
            MigrationExecutor(connection).migrate(latest)
