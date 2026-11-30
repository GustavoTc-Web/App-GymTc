import uuid
from datetime import datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone as django_timezone
from PIL import Image
from rest_framework.test import APIClient

from accounts.photos import prepare_photo
from workouts.models import Workout, WorkoutSession
from .models import GroupActivity, GroupMembership, PrivateGroup


def photo():
    image = BytesIO()
    Image.new("RGB", (90, 60), "navy").save(image, "PNG")
    return SimpleUploadedFile("check-in.png", image.getvalue(), content_type="image/png")


class CheckInTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.owner = users.create_user(email="owner@example.test", first_name="Lia")
        cls.member = users.create_user(email="member@example.test", first_name="Caio")
        cls.outsider = users.create_user(email="outsider@example.test", first_name="Rita")
        cls.group = PrivateGroup.objects.create(name="Novembro", owner=cls.owner)
        GroupMembership.objects.bulk_create([
            GroupMembership(group=cls.group, user=cls.owner),
            GroupMembership(group=cls.group, user=cls.member),
        ])

    def setUp(self):
        media = self.enterContext(TemporaryDirectory())
        self.enterContext(self.settings(MEDIA_ROOT=media))
        self.owner_client = self.login(self.owner)
        self.member_client = self.login(self.member)
        self.outsider_client = self.login(self.outsider)

    def login(self, user):
        client = APIClient(enforce_csrf_checks=True)
        client.force_login(user)
        return client

    def url(self, name, *args):
        return reverse(f"challenges:{name}", args=[self.group.pk, *args])

    def write(self, client, route, data=None, *, method="post", format="multipart"):
        token = client.get(reverse("accounts:csrf")).json()["csrfToken"]
        return getattr(client, method)(route, data or {}, format=format, HTTP_X_CSRFTOKEN=token)

    def session(self, user, started_at, status=WorkoutSession.Status.COMPLETED):
        session = WorkoutSession.objects.create(
            owner=user, status=status, workout_name="Título privado", start_key=uuid.uuid4(),
            ended_at=None if status == WorkoutSession.Status.IN_PROGRESS else datetime.now(timezone.utc) + timedelta(minutes=1),
        )
        session.started_at = started_at
        if session.ended_at:
            session.ended_at = started_at + timedelta(minutes=20)
        WorkoutSession.objects.filter(pk=session.pk).update(started_at=session.started_at, ended_at=session.ended_at)
        return session

    def test_combined_check_in_private_media_and_author_removal(self):
        session = self.session(self.member, datetime(2026, 11, 11, 19, tzinfo=timezone.utc))
        result = self.write(self.member_client, self.url("activities"), {
            "photo": photo(), "caption": "  Treino feito  ", "session_id": session.pk,
        })
        self.assertEqual(result.status_code, 201, result.data)
        post = result.json()
        self.assertEqual(post["caption"], "Treino feito")
        self.assertTrue(post["workout_linked"])
        member_feed = self.owner_client.get(self.url("activities")).json()["results"]
        self.assertEqual(member_feed[0]["photo_url"], post["photo_url"])
        self.assertNotIn("session_id", member_feed[0])
        self.assertNotIn("Título privado", str(member_feed))
        self.assertEqual(self.outsider_client.get(self.url("activities")).status_code, 404)
        self.assertEqual(self.outsider_client.get(post["photo_url"]).status_code, 404)
        self.assertEqual(APIClient().get(post["photo_url"]).status_code, 403)
        response = self.owner_client.get(post["photo_url"])
        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response["Cache-Control"])
        with Image.open(BytesIO(b"".join(response.streaming_content))) as image:
            self.assertEqual((image.format, image.size), ("JPEG", (90, 60)))
        route = self.url("activity-remove", post["id"])
        self.assertEqual(self.write(self.owner_client, route, format="json").status_code, 404)
        path = Path(GroupActivity.objects.get(pk=post["id"]).photo.path)
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(self.write(self.member_client, route, format="json").status_code, 200)
        self.assertFalse(path.exists())
        self.assertEqual(self.owner_client.get(post["photo_url"]).status_code, 404)
        self.assertTrue(WorkoutSession.objects.filter(pk=session.pk).exists())

    def test_csrf_upload_validation_and_own_completed_sessions(self):
        route = self.url("activities")
        self.assertEqual(self.member_client.post(route, {"photo": photo()}, format="multipart").status_code, 403)
        day = datetime(2026, 11, 11, 19, tzinfo=timezone.utc)
        foreign = self.session(self.owner, day)
        unfinished = self.session(self.member, day, WorkoutSession.Status.IN_PROGRESS)
        for data, expected in (
            ({"caption": "Só legenda"}, 400),
            ({"photo": SimpleUploadedFile("bad.png", b"fake", content_type="image/png")}, 400),
            ({"photo": photo(), "caption": "x" * 501}, 400),
            ({"photo": photo(), "session_id": foreign.pk}, 404),
            ({"photo": photo(), "session_id": unfinished.pk}, 404),
        ):
            with self.subTest(expected=expected, fields=data.keys()):
                self.assertEqual(self.write(self.member_client, route, data).status_code, expected)
        self.assertFalse(GroupActivity.objects.exists())

    def test_png_check_in_without_any_workouts(self):
        self.assertFalse(Workout.objects.filter(owner=self.member).exists())
        self.assertFalse(WorkoutSession.objects.filter(owner=self.member).exists())
        result = self.write(self.member_client, self.url("activities"), {"photo": photo(), "caption": "Treino de perna"})
        self.assertEqual(result.status_code, 201, result.data)
        post = self.owner_client.get(self.url("activities")).json()["results"][0]
        self.assertEqual(post["caption"], "Treino de perna")
        self.assertIsNone(post["completed_at"])
        self.assertFalse(post["workout_linked"])
        self.assertEqual(self.owner_client.get(post["photo_url"]).status_code, 200)
        self.assertEqual(self.outsider_client.get(post["photo_url"]).status_code, 404)
        rows = self.owner_client.get(self.url("ranking")).json()["results"]
        self.assertEqual([(row["member_id"], row["check_in_days"]) for row in rows], [(self.member.pk, 1), (self.owner.pk, 0)])

    def test_member_photo_matches_saved_profile_and_cover_is_owner_only(self):
        cropped = prepare_photo(photo(), crop={"crop_x": 30, "crop_y": 0, "crop_size": 60})
        self.member.photo.save(cropped.name, cropped)
        avatar = next(member["photo_url"] for member in self.owner_client.get(self.url("group-detail")).json()["members"]
                      if member["id"] == self.member.pk)
        self.assertEqual(b"".join(self.owner_client.get(avatar).streaming_content), Path(self.member.photo.path).read_bytes())
        self.assertEqual(self.outsider_client.get(avatar).status_code, 404)
        owner_photo = prepare_photo(photo(), crop={"crop_x": 0, "crop_y": 0, "crop_size": 60})
        self.owner.photo.save(owner_photo.name, owner_photo)
        owner_avatar = next(member["photo_url"] for member in self.member_client.get(self.url("group-detail")).json()["members"]
                            if member["id"] == self.owner.pk)
        self.assertEqual(b"".join(self.member_client.get(owner_avatar).streaming_content), Path(self.owner.photo.path).read_bytes())
        cover_url = self.url("group-photo")
        self.assertEqual(self.owner_client.post(cover_url, {"photo": photo()}, format="multipart").status_code, 403)
        self.assertEqual(self.write(self.member_client, cover_url, {"photo": photo()}).status_code, 403)
        self.assertEqual(self.write(self.member_client, cover_url, method="delete", format="json").status_code, 403)
        first = self.write(self.owner_client, cover_url, {"photo": photo()}).json()["photo_url"]
        self.assertEqual(self.member_client.get(reverse("challenges:groups")).json()[0]["photo_url"], first)
        self.assertEqual(self.member_client.get(first).status_code, 200)
        self.assertEqual(self.outsider_client.get(first).status_code, 404)
        self.group.refresh_from_db()
        old_cover = Path(self.group.photo.path)
        with self.captureOnCommitCallbacks(execute=True):
            second = self.write(self.owner_client, cover_url, {"photo": photo()}).json()["photo_url"]
        self.assertNotEqual(first, second)
        self.assertFalse(old_cover.exists())
        self.assertEqual(self.member_client.get(first).status_code, 404)
        self.assertIsNone(self.write(self.owner_client, cover_url, method="delete", format="json").json()["photo_url"])
        self.assertEqual(self.member_client.get(second).status_code, 404)
        GroupMembership.objects.filter(group=self.group, user=self.member).delete()
        self.assertEqual(self.owner_client.get(avatar).status_code, 404)

    def test_month_counts_distinct_local_days_outside_first_feed_page(self):
        users = get_user_model().objects
        equal = users.create_user(email="equal@example.test", first_name="Bia")
        zero = users.create_user(email="zero@example.test", first_name="Davi")
        GroupMembership.objects.bulk_create([GroupMembership(group=self.group, user=user) for user in (equal, zero)])
        for index in range(21):
            day = 1 if index == 0 else 12
            session = self.session(self.owner, datetime(2026, 11, day, 20, tzinfo=timezone.utc))
            GroupActivity.objects.create(group=self.group, user=self.owner, session=session,
                                         display_name="Lia", completed_at=session.ended_at)
        # 02:30 UTC de dezembro ainda é dia 30 de novembro em São Paulo.
        last_day = datetime(2026, 12, 1, 2, 30, tzinfo=timezone.utc)
        with patch("challenges.views.timezone", wraps=django_timezone) as clock:
            clock.now.return_value = last_day
            result = self.write(self.member_client, self.url("activities"), {"photo": photo()})
        self.assertEqual(result.status_code, 201, result.data)
        self.assertIsNone(result.json()["completed_at"])
        session = self.session(self.member, last_day)
        self.assertEqual(self.write(self.member_client, self.url("activities"), {"session_id": session.pk}).status_code, 409)
        another = self.session(equal, datetime(2026, 11, 6, 20, tzinfo=timezone.utc))
        result_equal = self.write(self.login(equal), self.url("activities"), {"session_id": another.pk})
        self.assertEqual(result_equal.status_code, 201)
        self.assertEqual(len(self.owner_client.get(self.url("activities")).json()["results"]), 20)
        ranking = self.url("ranking")
        self.assertEqual(self.outsider_client.get(ranking).status_code, 404)
        self.assertEqual(self.owner_client.get(ranking, {"month": "novembro"}).status_code, 400)
        rows = self.owner_client.get(ranking, {"month": "2026-11"}).json()["results"]
        self.assertEqual([(row["display_name"], row["rank"], row["check_in_days"]) for row in rows],
                         [("Lia", 1, 2), ("Bia", 2, 1), ("Caio", 2, 1), ("Davi", 4, 0)])
        self.assertTrue(all(row["check_in_days"] == 0 for row in self.owner_client.get(ranking, {"month": "2026-12"}).json()["results"]))
        self.write(self.member_client, self.url("activity-remove", result.json()["id"]), format="json")
        rows = self.owner_client.get(ranking, {"month": "2026-11"}).json()["results"]
        self.assertEqual([(row["rank"], row["check_in_days"]) for row in rows], [(1, 2), (2, 1), (3, 0), (3, 0)])
