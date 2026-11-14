import tempfile
import uuid
from pathlib import Path

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient

from workouts.models import SessionExercise, SessionSet, Workout, WorkoutExercise, WorkoutSession
from workouts.session_services import start_session
from .forms import ExerciseAdminForm
from .local_media_fixtures import GIF, MP4
from .models import Exercise
from .test_demonstrations import TEST_LINK


@override_settings(DEBUG=True, ALLOW_PENDING_DEMONSTRATIONS=True)
class LocalDemonstrationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(email="local-media@example.com")
        cls.staff = get_user_model().objects.create_user(email="local-media-admin@example.com", is_staff=True)
        cls.staff.user_permissions.add(Permission.objects.get(content_type__app_label="exercises", codename="change_exercise"))
        cls.exercise = Exercise.objects.create(name="Mídia local de teste", muscle_group="chest", equipment="dumbbell")
        cls.workout = Workout.objects.create(owner=cls.user, name="Ficha local de teste")
        WorkoutExercise.objects.create(workout=cls.workout, exercise=cls.exercise, position=1, sets=1, repetitions_min=8, repetitions_max=12)

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        context = self.settings(MEDIA_ROOT=directory.name)
        context.enable()
        self.addCleanup(context.disable)
        self.client = APIClient(enforce_csrf_checks=True)
        self.client.force_login(self.user)
        self.admin_client = APIClient(enforce_csrf_checks=True)
        self.admin_client.force_login(self.staff)
        self.details = reverse("exercise-demonstration", args=[self.exercise.pk])
        self.file = reverse("exercise-media", args=[self.exercise.pk])
        self.change = reverse("admin:exercises_exercise_change", args=[self.exercise.pk])

    def upload(self, kind="gif"):
        data, mime = (GIF, "image/gif") if kind == "gif" else (MP4, "video/mp4")
        return SimpleUploadedFile(f"pattern.{kind}", data, content_type=mime)

    def pending(self, kind="gif"):
        self.exercise.demonstration_file = self.upload(kind)
        self.exercise.full_clean()
        self.exercise.save()

    def test_admin_upload_pending_without_credits_immediately_available_for_both_real_formats(self):
        session, _ = start_session(self.user, self.workout.pk, uuid.uuid4())
        token = self.admin_client.get(reverse("accounts:csrf")).json()["csrfToken"]
        for kind, data, mime in (("gif", GIF, "image/gif"), ("mp4", MP4, "video/mp4")):
            with self.subTest(kind=kind):
                response = self.admin_client.post(self.change, {
                    "name": self.exercise.name, "muscle_group": "chest", "equipment": "dumbbell", "is_active": "on",
                    "media_review_status": "pending", "demonstration_file": self.upload(kind), "_save": "Salvar",
                }, format="multipart", HTTP_X_CSRFTOKEN=token)
                self.assertEqual(response.status_code, 302)
                self.exercise.refresh_from_db()
                self.assertEqual((self.exercise.media_review_status, self.exercise.media_source, self.exercise.media_license), ("pending", "", ""))
                self.assertEqual(Path(self.exercise.demonstration_file.path).read_bytes(), data)
                self.assertTrue(self.client.get(reverse("exercise-list")).json()[0]["has_demonstration"])
                self.assertTrue(self.client.get(reverse("workouts:detail", args=[self.workout.pk])).json()["items"][0]["exercise"]["has_demonstration"])
                self.assertTrue(self.client.get(reverse("workouts:session-detail", args=[session.pk])).json()["exercises"][0]["demonstration_exercise"]["has_demonstration"])
                details = self.client.get(self.details)
                self.assertEqual(details.status_code, 200)
                self.assertEqual(details.json()["url"], self.file)
                self.assertEqual((details.json()["source"], details.json()["license"]), ("", ""))
                response = self.client.get(self.file)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response["Content-Type"], mime)
                self.assertIn("no-store", response["Cache-Control"])
                self.assertEqual(b"".join(response.streaming_content), data)
                response = self.client.get(self.file, HTTP_RANGE="bytes=0-31")
                self.assertEqual(response.status_code, 206)
                self.assertEqual(b"".join(response.streaming_content), data[:32])

    def test_explicit_flag_and_debug_both_required_and_no_database_mutation(self):
        self.pending()
        before = list(Exercise.objects.values())
        for debug, flag, available in ((True, True, True), (True, False, False), (False, True, False), (False, False, False)):
            with self.subTest(debug=debug, flag=flag), self.settings(DEBUG=debug, ALLOW_PENDING_DEMONSTRATIONS=flag):
                self.assertEqual(self.exercise.has_demonstration, available)
                self.assertEqual(self.client.get(reverse("exercise-list")).json()[0]["has_demonstration"], available)
                self.assertEqual(self.client.get(self.details).status_code, 200 if available else 404)
                response = self.client.get(self.file)
                self.assertEqual(response.status_code, 200 if available else 404)
                if response.streaming:
                    b"".join(response.streaming_content)
                response = self.client.head(self.file)
                self.assertEqual(response.status_code, 200 if available else 404)
                if response.streaming:
                    b"".join(response.streaming_content)
        self.assertEqual(before, list(Exercise.objects.values()))

    def test_authorized_publication_remains_independent_of_local_flag(self):
        self.pending()
        self.exercise.media_review_status = "authorized"
        self.exercise.media_source, self.exercise.media_license = "Fixture", "Somente testes"
        self.exercise.full_clean()
        self.exercise.save()
        with self.settings(DEBUG=False, ALLOW_PENDING_DEMONSTRATIONS=False):
            self.assertTrue(self.exercise.has_demonstration)
            self.assertEqual(self.client.get(self.details).status_code, 200)

    def test_missing_media_stays_unavailable_and_unknown_status_not_released(self):
        self.assertFalse(self.exercise.has_demonstration)
        self.assertEqual(self.client.get(self.details).status_code, 404)
        self.pending()
        self.exercise.media_review_status = "unknown"
        self.exercise.save()
        self.assertFalse(self.exercise.has_demonstration)
        self.assertEqual(self.client.get(self.details).status_code, 404)

    def test_authentication_and_admin_csrf_not_bypassed_in_local_mode(self):
        self.pending()
        anonymous = APIClient(enforce_csrf_checks=True)
        for url in (self.details, self.file):
            self.assertEqual(anonymous.get(url).status_code, 403)
        self.assertEqual(self.admin_client.post(self.change, {}).status_code, 403)
        self.assertEqual(self.client.get(self.change).status_code, 302)
        token = self.client.get(reverse("accounts:csrf")).json()["csrfToken"]
        self.assertEqual(self.client.post(self.details, {}, format="json", HTTP_X_CSRFTOKEN=token).status_code, 405)

    def test_pending_links_follow_same_policy_and_provider_validation(self):
        self.exercise.demonstration_url = TEST_LINK
        self.exercise.full_clean()
        self.exercise.save()
        self.assertEqual(self.client.get(self.details).json()["url"], TEST_LINK)
        with self.settings(ALLOW_PENDING_DEMONSTRATIONS=False):
            self.assertEqual(self.client.get(self.details).status_code, 404)
        Exercise.objects.filter(pk=self.exercise.pk).update(demonstration_url="javascript:alert(1)")
        self.assertEqual(self.client.get(self.details).status_code, 404)

    def test_admin_validators_and_explicit_authorization_still_apply(self):
        values = {"name": "Teste", "muscle_group": "chest", "equipment": "dumbbell", "media_review_status": "pending"}
        for updates, files, expected in (
            ({"demonstration_url": "https://example.com/video.mp4"}, {}, "demonstration_url"),
            ({}, {"demonstration_file": SimpleUploadedFile("bad.gif", b"html", "image/gif")}, "demonstration_file"),
            ({"media_review_status": "authorized"}, {"demonstration_file": self.upload()}, "media_source"),
        ):
            form = ExerciseAdminForm({**values, **updates}, files)
            self.assertFalse(form.is_valid())
            self.assertIn(expected, form.errors)
        self.assertIn("Modo local ativo", ExerciseAdminForm().fields["media_review_status"].help_text)
        with self.settings(ALLOW_PENDING_DEMONSTRATIONS=False):
            self.assertNotIn("Modo local ativo", ExerciseAdminForm().fields["media_review_status"].help_text)

    def test_reading_does_not_change_plan_session_sets_or_review(self):
        self.pending("mp4")
        session, _ = start_session(self.user, self.workout.pk, uuid.uuid4())
        models = (Exercise, Workout, WorkoutExercise, WorkoutSession, SessionExercise, SessionSet)
        before = [list(model.objects.order_by("pk").values()) for model in models]
        self.client.get(self.details)
        response = self.client.get(self.file)
        self.assertEqual(b"".join(response.streaming_content), MP4)
        self.assertEqual(before, [list(model.objects.order_by("pk").values()) for model in models])
        self.assertEqual(session.revision, 0)
