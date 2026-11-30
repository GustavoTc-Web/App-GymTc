"""Synthetic media and exercises exist only in the isolated Django test database."""

import base64
import tempfile
import uuid
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from rest_framework.test import APIClient

from workouts.models import SessionExercise, SessionSet, Workout, WorkoutExercise, WorkoutSession
from workouts.session_services import start_session
from .forms import ExerciseAdminForm
from .media import demonstration_upload_to, supported_video, validate_demonstration_file
from .models import Exercise

GIF = base64.b64decode("R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7")
TEST_LINK = "https://upload.wikimedia.org/wikipedia/commons/a/ab/Isolated_test_fixture.webm"


def gif():
    return SimpleUploadedFile("teste.gif", GIF, content_type="image/gif")


class DemonstrationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(email="media@example.com", password="Senha_de_teste_984!")
        cls.exercise = Exercise.objects.create(name="Exercício de teste", muscle_group="quadriceps", equipment="machine")

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.settings_context = self.settings(MEDIA_ROOT=self.directory.name)
        self.settings_context.enable()
        self.addCleanup(self.settings_context.disable)
        self.client = APIClient(enforce_csrf_checks=True)
        self.client.force_login(self.user)
        self.detail_url = reverse("exercise-demonstration", args=[self.exercise.pk])
        self.file_url = reverse("exercise-media", args=[self.exercise.pk])

    def attach(self):
        self.exercise.demonstration_file = gif()
        self.exercise.media_review_status = Exercise.MediaReviewStatus.AUTHORIZED
        self.exercise.media_source = "Fixture isolado, sem técnica de exercício"
        self.exercise.media_license = "Criado somente para testes"
        self.exercise.execution_description = "Descrição textual de teste."
        self.exercise.full_clean()
        self.exercise.save()

    def test_no_media_keeps_catalog_and_workout_usable(self):
        self.assertFalse(self.exercise.has_demonstration)
        self.assertEqual(self.client.get(self.detail_url).status_code, 404)
        self.assertEqual(self.client.get(self.file_url).status_code, 404)
        row = self.client.get(reverse("exercise-list")).json()[0]
        self.assertFalse(row["has_demonstration"])
        self.assertNotIn("demonstration_file", row)
        self.assertNotIn("url", row)

    def test_file_is_uuid_named_and_only_requested_from_private_route(self):
        self.attach()
        self.assertRegex(self.exercise.demonstration_file.name, r"^demonstrations/[a-f0-9]{32}\.gif$")
        data = self.client.get(self.detail_url).json()
        self.assertEqual((data["kind"], data["url"]), ("gif", self.file_url))
        self.assertEqual(data["description"], self.exercise.execution_description)
        response = self.client.get(self.file_url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/gif")
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(b"".join(response.streaming_content), GIF)

    def test_anonymous_and_nonstaff_cannot_write_or_bypass_admin(self):
        self.attach()
        anonymous = APIClient(enforce_csrf_checks=True)
        for url in (self.detail_url, self.file_url):
            self.assertEqual(anonymous.get(url).json()["code"], "not_authenticated")
            token = self.client.get(reverse("accounts:csrf")).json()["csrfToken"]
            for method in ("post", "put", "patch", "delete"):
                response = getattr(self.client, method)(url, {}, format="json", HTTP_X_CSRFTOKEN=token)
                self.assertEqual(response.status_code, 405)
        response = self.client.get(reverse("admin:exercises_exercise_change", args=[self.exercise.pk]))
        self.assertEqual(response.status_code, 302)

    def test_byte_ranges_allow_seeking_and_reject_invalid_ranges(self):
        self.attach()
        for header, expected in (("bytes=1-5", GIF[1:6]), ("bytes=5-", GIF[5:]), ("bytes=-5", GIF[-5:])):
            response = self.client.get(self.file_url, HTTP_RANGE=header)
            self.assertEqual(response.status_code, 206)
            self.assertEqual(int(response["Content-Length"]), len(expected))
            self.assertEqual(b"".join(response.streaming_content), expected)
        for header in ("bytes=99-100", "bytes=8-2", "bytes=-0", "bytes=0-1,4-5", "invalid"):
            self.assertEqual(self.client.get(self.file_url, HTTP_RANGE=header).status_code, 416)

    def test_missing_file_has_recoverable_error_without_breaking_catalog(self):
        self.attach()
        Path(self.exercise.demonstration_file.path).unlink()
        self.assertEqual(self.client.get(self.file_url).status_code, 404)
        self.assertEqual(self.client.get(reverse("exercise-list")).status_code, 200)
        with self.assertRaises(ValidationError):
            Exercise.objects.get(pk=self.exercise.pk).full_clean()

    def test_supported_direct_links_only_use_the_explicit_provider(self):
        for link in (TEST_LINK, TEST_LINK.replace(".webm", ".mp4")):
            self.assertEqual(supported_video(link), {"url": link})
        self.exercise.demonstration_url = TEST_LINK
        self.exercise.media_review_status = Exercise.MediaReviewStatus.AUTHORIZED
        self.exercise.media_source, self.exercise.media_license = "Fixture", "Somente teste"
        self.exercise.full_clean()
        self.exercise.save()
        data = self.client.get(self.detail_url).json()
        self.assertEqual(data["kind"], "video")
        self.assertEqual(data["url"], TEST_LINK)
        self.assertNotIn("embed_url", data)

    def test_unsafe_and_unsupported_links_are_rejected(self):
        for link in (
            TEST_LINK.replace("https:", "http:"), "javascript:alert(1)", "data:text/html,teste",
            TEST_LINK.replace("https:", ""), TEST_LINK.replace("upload.wikimedia.org", "upload.wikimedia.org.evil.example"),
            TEST_LINK.replace("https://", "https://user@"), TEST_LINK.replace(".org/", ".org:443/"),
            "https://127.0.0.1/video.mp4", TEST_LINK + "#fragment", TEST_LINK + "?param=1",
            '<iframe src="https://example.com"></iframe>', "https://vimeo.com/123456789",
            "https://www.youtube.com/watch?v=TESTvideo01", TEST_LINK.replace(".webm", ".html"),
            "https://commons.wikimedia.org/wiki/File:Isolated_test_fixture.webm",
        ):
            with self.subTest(link=link), self.assertRaises(ValidationError):
                supported_video(link)

    def test_invalid_link_inserted_outside_admin_never_reaches_frontend(self):
        Exercise.objects.filter(pk=self.exercise.pk).update(
            demonstration_url="javascript:alert(1)", media_review_status=Exercise.MediaReviewStatus.AUTHORIZED,
            media_source="Fixture", media_license="Somente testes",
        )
        self.assertEqual(self.client.get(self.detail_url).status_code, 404)

    def test_file_type_signature_and_size_validation(self):
        validate_demonstration_file(gif())
        for name, data, mime in (
            ("file.svg", b"<svg/>", "image/svg+xml"), ("file.gif", b"<script>bad</script>", "image/gif"),
            ("file.mp4", GIF, "video/mp4"), ("file.gif", GIF, "text/html"), ("file.gif", b"", "image/gif"),
            ("file.webm", b"\x1aE\xdf\xa3matroska", "video/webm"),
        ):
            with self.subTest(name=name, mime=mime), self.assertRaises(ValidationError):
                validate_demonstration_file(SimpleUploadedFile(name, data, content_type=mime))
        for name, size in (("large.gif", 8 * 1024 * 1024 + 1), ("large.mp4", 20 * 1024 * 1024 + 1)):
            upload = SimpleUploadedFile(name, b"x")
            upload.size = size
            with self.assertRaises(ValidationError):
                validate_demonstration_file(upload)
        for name, header, mime in (
            ("file.mp4", b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isom", "video/mp4"),
            ("file.webm", b"\x1aE\xdf\xa3\x42\x82\x84webm", "video/webm"),
        ):
            validate_demonstration_file(SimpleUploadedFile(name, header, content_type=mime))
        self.assertNotIn("..", demonstration_upload_to(None, "../../test.gif"))

    def test_admin_validates_metadata_exclusivity_and_retains_existing_id(self):
        values = {"name": self.exercise.name, "muscle_group": "quadriceps", "equipment": "machine", "is_active": True,
                  "media_review_status": Exercise.MediaReviewStatus.AUTHORIZED}
        form = ExerciseAdminForm(values, {"demonstration_file": gif()}, instance=self.exercise)
        self.assertFalse(form.is_valid())
        self.assertIn("media_source", form.errors)
        self.assertIn("media_license", form.errors)
        values.update(media_source="Fixture", media_license="Somente testes")
        values["demonstration_url"] = TEST_LINK
        form = ExerciseAdminForm(values, {"demonstration_file": gif()}, instance=Exercise.objects.get(pk=self.exercise.pk))
        self.assertFalse(form.is_valid())
        self.assertIn("demonstration_url", form.errors)
        values["demonstration_url"] = ""
        form = ExerciseAdminForm(values, {"demonstration_file": gif()}, instance=Exercise.objects.get(pk=self.exercise.pk))
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save().pk, self.exercise.pk)
        # A declared MIME mismatch must also be caught through ModelForm/FieldFile.
        form = ExerciseAdminForm(values, {"demonstration_file": SimpleUploadedFile("bad.gif", GIF, "text/html")}, instance=self.exercise)
        self.assertFalse(form.is_valid())
        self.assertIn("demonstration_file", form.errors)

    def test_all_classifications_and_leg_subdivisions_are_preserved(self):
        for code in Exercise.MuscleGroup.values:
            Exercise.objects.create(name=f"Fixture {code}", muscle_group=code, equipment="dumbbell")
        rows = self.client.get(reverse("exercise-list")).json()
        self.assertEqual({row["muscle_group"] for row in rows}, set(Exercise.MuscleGroup.values))
        data = self.client.get(reverse("exercise-metadata")).json()
        legs = data["muscle_group_sections"][0]
        self.assertEqual(legs["label"], "Pernas")
        self.assertEqual(set(legs["groups"]), {"quadriceps", "hamstrings", "glutes", "calves", "adductors"})
        self.assertTrue(set(legs["groups"]) <= {group["value"] for group in data["muscle_groups"]})
        filtered = self.client.get(reverse("exercise-list"), {"search": "Fixture", "equipment": "dumbbell"}).json()
        self.assertEqual(len(filtered), len(Exercise.MuscleGroup.values))

    def test_media_is_current_catalog_content_not_session_or_plan_history(self):
        workout = Workout.objects.create(owner=self.user, name="Ficha fixture")
        WorkoutExercise.objects.create(workout=workout, exercise=self.exercise, position=1, sets=1, repetitions_min=8, repetitions_max=12)
        session, _ = start_session(self.user, workout.pk, uuid.uuid4())
        item = session.exercises.get()
        series = item.sets.get()
        series.load_kg, series.repetitions, series.completed = "25.500", 10, True
        series.save()
        models = (Workout, WorkoutExercise, WorkoutSession, SessionExercise, SessionSet)
        before = [list(model.objects.values()) for model in models]
        self.attach()
        self.exercise.name = "Nome atual diferente"
        self.exercise.is_active = False
        self.exercise.save()
        detail = self.client.get(reverse("workouts:session-detail", args=[session.pk])).json()
        self.assertEqual(detail["exercises"][0]["exercise_name"], "Exercício de teste")
        self.assertTrue(detail["exercises"][0]["demonstration_exercise"]["has_demonstration"])
        self.assertEqual(self.client.get(self.detail_url).status_code, 200)
        self.assertEqual(before, [list(model.objects.values()) for model in models])
        SessionExercise.objects.filter(pk=item.pk).update(source_exercise=None)
        detail = self.client.get(reverse("workouts:session-detail", args=[session.pk])).json()
        self.assertIsNone(detail["exercises"][0]["demonstration_exercise"])
        self.assertEqual(detail["exercises"][0]["sets"][0]["load_kg"], "25.500")


class DemonstrationMigrationTests(TransactionTestCase):
    def test_additive_upgrade_preserves_existing_catalog_plans_sessions_and_history(self):
        executor = MigrationExecutor(connection)
        latest = executor.loader.graph.leaf_nodes()
        old = [("accounts", "0001_initial"), ("exercises", "0001_initial"), ("workouts", "0002_workoutsession_sessionexercise_sessionset_and_more")]
        try:
            executor.migrate(old)
            apps = executor.loader.project_state(old).apps
            User = apps.get_model("accounts", "User")
            OldExercise = apps.get_model("exercises", "Exercise")
            OldWorkout = apps.get_model("workouts", "Workout")
            OldItem = apps.get_model("workouts", "WorkoutExercise")
            OldSession = apps.get_model("workouts", "WorkoutSession")
            OldSessionExercise = apps.get_model("workouts", "SessionExercise")
            OldSet = apps.get_model("workouts", "SessionSet")
            from django.utils import timezone
            user = User.objects.create(email="upgrade@example.com")
            exercise = OldExercise.objects.create(id=4321, name="Cadastro anterior", muscle_group="calves", equipment="machine")
            workout = OldWorkout.objects.create(owner=user, name="Ficha anterior")
            OldItem.objects.create(workout=workout, exercise=exercise, position=1, sets=2, repetitions_min=8, repetitions_max=10)
            session = OldSession.objects.create(owner=user, source_workout=workout, start_key=uuid.uuid4(), workout_name="Histórico anterior")
            # Complete the old session with its original state constraint.
            OldSession.objects.filter(pk=session.pk).update(status="completed", ended_at=timezone.now())
            item = OldSessionExercise.objects.create(session=session, source_exercise=exercise, exercise_name="Cópia histórica", muscle_group="calves", muscle_group_label="Panturrilhas", equipment="machine", equipment_label="Máquina", position=1, planned_sets=2, repetitions_min=8, repetitions_max=10)
            OldSet.objects.create(session_exercise=item, position=1, load_kg="12.500", repetitions=9, completed=True)
            models = (User, OldExercise, OldWorkout, OldItem, OldSession, OldSessionExercise, OldSet)
            before = [list(model.objects.order_by("pk").values()) for model in models]
            MigrationExecutor(connection).migrate(latest)
            for model, expected in zip(models, before):
                self.assertEqual(list(model.objects.order_by("pk").values()), expected)
            current = Exercise.objects.get(pk=4321)
            self.assertFalse(current.has_demonstration)
            self.assertEqual(current.execution_description, "")
            self.assertEqual(Exercise.objects.count(), 1)
        finally:
            MigrationExecutor(connection).migrate(latest)
