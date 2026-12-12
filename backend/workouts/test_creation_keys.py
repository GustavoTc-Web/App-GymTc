from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from .models import CardioSession, Workout


class CreationKeyTests(TestCase):
    def setUp(self):
        users = get_user_model().objects
        self.owner = users.create_user(email="author@example.test")
        self.other = users.create_user(email="other@example.test")

    def post(self, owner, url, payload, key, *, with_csrf=True):
        client = APIClient(enforce_csrf_checks=True)
        client.force_login(owner)
        headers = {"HTTP_IDEMPOTENCY_KEY": str(key)}
        if with_csrf:
            headers["HTTP_X_CSRFTOKEN"] = client.get(reverse("accounts:csrf")).json()["csrfToken"]
        return client.post(url, payload, format="json", **headers)

    def test_retry_after_response_loss_reuses_record_and_scopes_key_to_owner(self):
        cases = [
            ("workouts:list", Workout, {"name": "Push", "items": []}, {"name": "Pull"}),
            ("workouts:cardio", CardioSession, {
                "modality": "running", "performed_on": timezone.localdate().isoformat(),
                "duration_minutes": 30, "distance_km": "5",
            }, {"duration_minutes": 35}),
        ]
        for route, model, payload, change in cases:
            with self.subTest(route=route):
                key, url = uuid4(), reverse(route)
                first = self.post(self.owner, url, payload, key)
                self.assertEqual(first.status_code, 201, first.data)
                replay = self.post(self.owner, url, payload, key)
                self.assertEqual(replay.status_code, 200)
                self.assertEqual(replay.data["id"], first.data["id"])
                conflict = self.post(self.owner, url, payload | change, key)
                self.assertEqual(conflict.status_code, 409)
                self.assertEqual(model.objects.filter(owner=self.owner).count(), 1)
                private = self.post(self.other, url, payload, key)
                self.assertEqual(private.status_code, 201)
                self.assertNotEqual(private.data["id"], first.data["id"])

    def test_invalid_or_csrf_rejected_request_does_not_consume_key(self):
        url, key = reverse("workouts:list"), uuid4()
        expected = {"name": "Push", "items": []}
        self.assertEqual(self.post(self.owner, url, expected, key, with_csrf=False).status_code, 403)
        self.assertEqual(self.post(self.owner, url, expected, "invalid").status_code, 400)
        self.assertEqual(self.post(self.owner, url, {"name": " ", "items": []}, key).status_code, 400)
        self.assertEqual(self.post(self.owner, url, expected, key).status_code, 201)
        self.assertEqual(Workout.objects.count(), 1)
