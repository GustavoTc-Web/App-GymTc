import tempfile
import uuid
from pathlib import Path
from unittest.mock import patch

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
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
from .models import Exercise
from .test_demonstrations import GIF, TEST_LINK, gif


class MediaReviewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(email="review-user@example.com")
        cls.staff = get_user_model().objects.create_user(email="review-admin@example.com", is_staff=True)
        cls.staff.user_permissions.add(*Permission.objects.filter(content_type__app_label="exercises", codename__in=["view_exercise", "change_exercise"]))
        cls.exercise = Exercise.objects.create(name="Exercício de revisão", muscle_group="chest", equipment="dumbbell")

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        context = self.settings(MEDIA_ROOT=self.directory.name)
        context.enable()
        self.addCleanup(context.disable)
        self.client = APIClient(enforce_csrf_checks=True)
        self.client.force_login(self.user)
        self.staff_client = APIClient(enforce_csrf_checks=True)
        self.staff_client.force_login(self.staff)
        self.detail_url = reverse("exercise-demonstration", args=[self.exercise.pk])
        self.file_url = reverse("exercise-media", args=[self.exercise.pk])
        self.preview_url = reverse("admin:exercises_exercise_demonstration_preview", args=[self.exercise.pk])
        self.preview_file_url = reverse("admin:exercises_exercise_demonstration_preview_media", args=[self.exercise.pk])
        self.change_url = reverse("admin:exercises_exercise_change", args=[self.exercise.pk])

    def values(self, **changes):
        values = {"name": self.exercise.name, "muscle_group": "chest", "equipment": "dumbbell", "is_active": "on",
                  "media_review_status": "pending", "_save": "Salvar"}
        values.update(changes)
        return values

    def post_admin(self, values):
        token = self.staff_client.get(reverse("accounts:csrf")).json()["csrfToken"]
        return self.staff_client.post(self.change_url, values, format="multipart", HTTP_X_CSRFTOKEN=token)

    def pending_file(self):
        self.exercise.demonstration_file = gif()
        self.exercise.full_clean()
        self.exercise.save()

    def test_admin_saves_pending_file_with_no_credits_on_same_exercise(self):
        response = self.post_admin(self.values(demonstration_file=gif()))
        self.assertEqual(response.status_code, 302)
        self.exercise.refresh_from_db()
        self.assertEqual(self.exercise.media_review_status, "pending")
        self.assertEqual(self.exercise.media_source, "")
        self.assertEqual(self.exercise.media_license, "")
        self.assertEqual(Exercise.objects.count(), 1)
        self.assertEqual(Path(self.exercise.demonstration_file.path).read_bytes(), GIF)

    def test_admin_saves_pending_link_with_no_credits(self):
        response = self.post_admin(self.values(demonstration_url=TEST_LINK))
        self.assertEqual(response.status_code, 302)
        self.exercise.refresh_from_db()
        self.assertEqual(self.exercise.demonstration_url, TEST_LINK)
        self.assertFalse(self.exercise.has_demonstration)

    def test_pending_preview_page_and_uploaded_bytes_are_admin_only(self):
        self.pending_file()
        response = self.staff_client.get(self.preview_url)
        self.assertContains(response, "Permissão pendente")
        self.assertContains(response, self.preview_file_url)
        self.assertContains(response, "Ainda não informada.")
        self.assertNotContains(response, self.file_url)
        self.assertIn("no-store", response["Cache-Control"])
        response = self.staff_client.get(self.preview_file_url)
        self.assertEqual(response["Content-Type"], "image/gif")
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(b"".join(response.streaming_content), GIF)
        for client in (self.client, APIClient(enforce_csrf_checks=True)):
            for url in (self.preview_url, self.preview_file_url):
                self.assertEqual(client.get(url).status_code, 302)

    def test_staff_requires_exercise_permission_to_preview(self):
        self.pending_file()
        staff = get_user_model().objects.create_user(email="staff-no-permission@example.com", is_staff=True)
        client = APIClient(enforce_csrf_checks=True)
        client.force_login(staff)
        for url in (self.preview_url, self.preview_file_url):
            self.assertEqual(client.get(url).status_code, 403)
        staff.user_permissions.add(Permission.objects.get(content_type__app_label="exercises", codename="view_exercise"))
        # Somente visualizar é suficiente; não concede edição.
        response = client.get(self.preview_file_url)
        self.assertEqual(response.status_code, 200)
        response.close()

    def test_pending_link_preview_validates_provider_and_escapes_text(self):
        self.exercise.demonstration_url = TEST_LINK
        self.exercise.media_source = "<script>texto não confiável</script>"
        self.exercise.full_clean()
        self.exercise.save()
        response = self.staff_client.get(self.preview_url)
        self.assertContains(response, TEST_LINK)
        self.assertContains(response, "&lt;script&gt;")
        self.assertNotContains(response, self.exercise.media_source)
        self.assertEqual(response["Referrer-Policy"], "no-referrer")
        Exercise.objects.filter(pk=self.exercise.pk).update(demonstration_url="javascript:alert(1)")
        self.assertEqual(self.staff_client.get(self.preview_url).status_code, 404)

    def test_authorization_requires_both_nonblank_credits(self):
        self.pending_file()
        filename = self.exercise.demonstration_file.name
        for source, license in (("", ""), ("   ", "Fixture"), ("Fixture", " \t")):
            values = self.values(media_review_status="authorized", media_source=source, media_license=license)
            form = ExerciseAdminForm(values, instance=Exercise.objects.get(pk=self.exercise.pk))
            self.assertFalse(form.is_valid())
            self.assertTrue({"media_source", "media_license"} & set(form.errors))
        response = self.post_admin(self.values(media_review_status="authorized"))
        self.assertEqual(response.status_code, 200)
        self.exercise.refresh_from_db()
        self.assertEqual(self.exercise.media_review_status, "pending")
        self.assertEqual(self.exercise.demonstration_file.name, filename)
        self.assertEqual(Path(self.exercise.demonstration_file.path).read_bytes(), GIF)

    def test_credits_alone_do_not_authorize_and_admin_can_explicitly_authorize(self):
        self.pending_file()
        filename = self.exercise.demonstration_file.name
        self.post_admin(self.values(media_source="Fixture", media_license="Somente testes"))
        self.exercise.refresh_from_db()
        self.assertFalse(self.exercise.has_demonstration)
        response = self.post_admin(self.values(media_review_status="authorized", media_source="Fixture", media_license="Somente testes"))
        self.assertEqual(response.status_code, 302)
        self.exercise.refresh_from_db()
        self.assertTrue(self.exercise.has_demonstration)
        self.assertEqual(self.exercise.demonstration_file.name, filename)
        self.assertEqual(self.client.get(self.detail_url).status_code, 200)
        response = self.client.get(self.file_url)
        self.assertEqual(b"".join(response.streaming_content), GIF)

    def test_direct_file_get_head_and_range_blocked_before_open(self):
        self.pending_file()
        with patch("django.db.models.fields.files.FieldFile.open", side_effect=AssertionError("Não deve abrir rascunho pela API")):
            for method, headers in (("get", {}), ("head", {}), ("get", {"HTTP_RANGE": "bytes=0-5"}), ("get", {"HTTP_RANGE": "invalid"})):
                for client in (self.client, self.staff_client):
                    response = getattr(client, method)(self.file_url, **headers)
                    self.assertEqual(response.status_code, 404)
        self.assertEqual(self.client.get(self.detail_url).status_code, 404)

    def test_pending_link_is_not_exposed_in_api_even_with_credits(self):
        self.exercise.demonstration_url = TEST_LINK
        self.exercise.media_source, self.exercise.media_license = "Fixture", "Somente testes"
        self.exercise.full_clean()
        self.exercise.save()
        response = self.client.get(self.detail_url)
        self.assertEqual(response.status_code, 404)
        self.assertNotIn(TEST_LINK, response.content.decode())
        row = self.client.get(reverse("exercise-list")).json()[0]
        self.assertFalse(row["has_demonstration"])
        self.assertNotIn("media_review_status", row)

    def test_pending_has_no_public_filesystem_route_even_in_debug(self):
        self.pending_file()
        with self.settings(DEBUG=True):
            for client in (self.client, APIClient(enforce_csrf_checks=True)):
                self.assertEqual(client.get("/media/" + self.exercise.demonstration_file.name).status_code, 404)
                self.assertEqual(client.get("/data/media/" + self.exercise.demonstration_file.name).status_code, 404)

    def test_revoking_authorization_immediately_blocks_previous_urls_without_changing_history(self):
        self.pending_file()
        workout = Workout.objects.create(owner=self.user, name="Ficha preservada")
        WorkoutExercise.objects.create(workout=workout, exercise=self.exercise, position=1, sets=1, repetitions_min=8, repetitions_max=12)
        session, _ = start_session(self.user, workout.pk, uuid.uuid4())
        self.post_admin(self.values(media_review_status="authorized", media_source="Fixture", media_license="Teste"))
        models = (Workout, WorkoutExercise, WorkoutSession, SessionExercise, SessionSet)
        before = [list(model.objects.order_by("pk").values()) for model in models]
        self.assertTrue(self.client.get(reverse("workouts:session-detail", args=[session.pk])).json()["exercises"][0]["demonstration_exercise"]["has_demonstration"])
        self.post_admin(self.values())
        self.assertEqual(self.client.get(self.detail_url).status_code, 404)
        self.assertEqual(self.client.get(self.file_url).status_code, 404)
        self.assertFalse(self.client.get(reverse("workouts:session-detail", args=[session.pk])).json()["exercises"][0]["demonstration_exercise"]["has_demonstration"])
        self.assertFalse(self.client.get(reverse("workouts:detail", args=[workout.pk])).json()["items"][0]["exercise"]["has_demonstration"])
        self.assertEqual(before, [list(model.objects.order_by("pk").values()) for model in models])

    def test_pending_still_validates_file_url_and_exclusivity(self):
        for changes, files, field in (
            ({"demonstration_url": "https://example.com/video.mp4"}, {}, "demonstration_url"),
            ({}, {"demonstration_file": SimpleUploadedFile("bad.gif", b"<html>invalid</html>", "image/gif")}, "demonstration_file"),
            ({"demonstration_url": TEST_LINK}, {"demonstration_file": gif()}, "demonstration_url"),
        ):
            form = ExerciseAdminForm(self.values(**changes), files, instance=Exercise.objects.get(pk=self.exercise.pk))
            self.assertFalse(form.is_valid())
            self.assertIn(field, form.errors)

    def test_preview_range_widget_listing_filter_and_csrf(self):
        self.pending_file()
        response = self.staff_client.get(self.preview_file_url, HTTP_RANGE="bytes=1-5")
        self.assertEqual(response.status_code, 206)
        self.assertEqual(b"".join(response.streaming_content), GIF[1:6])
        form = ExerciseAdminForm(instance=self.exercise)
        self.assertEqual(form.fields["demonstration_file"].widget.media_url, self.preview_file_url)
        change = self.staff_client.get(self.change_url)
        self.assertContains(change, self.preview_file_url)
        self.assertContains(change, self.preview_url)
        listing = self.staff_client.get(reverse("admin:exercises_exercise_changelist"), {"media_review_status__exact": "pending"})
        self.assertContains(listing, self.exercise.name)
        self.assertContains(listing, "Permissão pendente")
        model_admin = admin.site._registry[Exercise]
        self.assertIn("media_review_status", model_admin.list_display)
        self.assertIn("media_review_status", model_admin.list_filter)
        self.assertEqual(self.staff_client.post(self.change_url, self.values()).status_code, 403)

    def test_approved_flag_without_credits_fails_closed_even_bypassing_admin(self):
        self.pending_file()
        Exercise.objects.filter(pk=self.exercise.pk).update(media_review_status="authorized")
        for url in (self.detail_url, self.file_url):
            self.assertEqual(self.client.get(url).status_code, 404)
        self.exercise.refresh_from_db()
        with self.assertRaises(ValidationError):
            self.exercise.full_clean()


class MediaReviewMigrationTests(TransactionTestCase):
    def test_all_existing_media_become_pending_without_altering_previous_data_or_files(self):
        executor = MigrationExecutor(connection)
        latest = executor.loader.graph.leaf_nodes()
        old = [("accounts", "0001_initial"), ("exercises", "0002_exercise_demonstration_file_and_more"), ("workouts", "0002_workoutsession_sessionexercise_sessionset_and_more")]
        with tempfile.TemporaryDirectory() as directory, self.settings(MEDIA_ROOT=directory):
            try:
                executor.migrate(old)
                apps = executor.loader.project_state(old).apps
                OldExercise = apps.get_model("exercises", "Exercise")
                old_models = [apps.get_model(app, name) for app, name in (
                    ("accounts", "User"), ("exercises", "Exercise"), ("workouts", "Workout"),
                    ("workouts", "WorkoutExercise"), ("workouts", "WorkoutSession"),
                    ("workouts", "SessionExercise"), ("workouts", "SessionSet"),
                )]
                User, _, Plan, Item, Session, SessionItem, Set = old_models
                user = User.objects.create(email="old-review@example.com")
                uploaded = OldExercise.objects.create(name="Arquivo anterior", muscle_group="chest", equipment="machine",
                    demonstration_file="demonstrations/previous.gif", media_source="Origem preenchida", media_license="Permissão não conferida")
                linked = OldExercise.objects.create(name="Link anterior", muscle_group="chest", equipment="barbell",
                    demonstration_url=TEST_LINK, media_source="Origem preenchida", media_license="Licença preenchida")
                OldExercise.objects.create(name="Sem mídia", muscle_group="back", equipment="dumbbell")
                path = Path(directory) / uploaded.demonstration_file.name
                path.parent.mkdir()
                path.write_bytes(GIF)
                plan = Plan.objects.create(owner=user, name="Ficha anterior")
                Item.objects.create(workout=plan, exercise=uploaded, position=1, sets=1, repetitions_min=8, repetitions_max=12)
                session = Session.objects.create(owner=user, source_workout=plan, start_key=uuid.uuid4(), workout_name="Cópia anterior")
                from django.utils import timezone
                Session.objects.filter(pk=session.pk).update(status="completed", ended_at=timezone.now())
                item = SessionItem.objects.create(session=session, source_exercise=uploaded, exercise_name=uploaded.name, muscle_group="chest", muscle_group_label="Peito",
                    equipment="machine", equipment_label="Máquina", position=1, planned_sets=1, repetitions_min=8, repetitions_max=12)
                Set.objects.create(session_exercise=item, position=1, load_kg="25.500", repetitions=10, completed=True)
                before = [list(model.objects.order_by("pk").values()) for model in old_models]
                MigrationExecutor(connection).migrate(latest)
                self.assertEqual(before, [list(model.objects.order_by("pk").values()) for model in old_models])
                self.assertEqual(set(Exercise.objects.values_list("media_review_status", flat=True)), {"pending"})
                for pk in (uploaded.pk, linked.pk):
                    self.assertFalse(Exercise.objects.get(pk=pk).has_demonstration)
                self.assertEqual(path.read_bytes(), GIF)
            finally:
                MigrationExecutor(connection).migrate(latest)
