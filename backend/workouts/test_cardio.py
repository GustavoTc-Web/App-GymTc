from datetime import date, timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from .models import CardioSession


class CardioTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = get_user_model().objects.create_user(email="cardio@example.test")
        cls.other = get_user_model().objects.create_user(email="other-cardio@example.test")

    def setUp(self):
        self.today = date(2026, 1, 1)
        fixed_date = patch("workouts.cardio_views.timezone.localdate", return_value=self.today)
        fixed_date.start()
        self.addCleanup(fixed_date.stop)
        self.client = APIClient(enforce_csrf_checks=True)
        self.client.force_login(self.owner)
        self.url = reverse("workouts:cardio")
        self.running = {
            "modality": "running", "performed_on": self.today.isoformat(),
            "duration_minutes": 30, "distance_km": "5",
        }

    def write(self, method, url, data):
        token = self.client.get(reverse("accounts:csrf")).json()["csrfToken"]
        return getattr(self.client, method)(url, data, format="json", HTTP_X_CSRFTOKEN=token)

    def detail(self, pk):
        return reverse("workouts:cardio-detail", args=[pk])

    def test_two_activities_on_same_day_with_pace_and_week_totals(self):
        run = self.write("post", self.url, self.running)
        self.assertEqual(run.status_code, 201, run.data)
        self.assertEqual(run.json()["pace_seconds_per_km"], 360)
        stairs = self.write("post", self.url, {
            "modality": "stairs", "performed_on": self.today.isoformat(), "duration_minutes": 15,
        })
        self.assertEqual(stairs.status_code, 201, stairs.data)
        self.assertIsNone(stairs.json()["distance_km"])
        self.assertIsNone(stairs.json()["pace_seconds_per_km"])
        response = self.client.get(self.url)
        data = response.json()
        self.assertEqual(data["today"], self.today.isoformat())
        self.assertEqual(len(data["weeks"]), 8)
        self.assertEqual(data["weeks"][-1], {"starts_on": "2025-12-29", "minutes": 45, "sessions": 2})
        self.assertEqual(data["weeks"][-2], {"starts_on": "2025-12-22", "minutes": 0, "sessions": 0})
        self.assertEqual([item["modality_label"] for item in data["results"]], ["Escada", "Corrida"])
        self.assertEqual(len(data["modalities"]), 6)
        self.assertIn("no-store", response["Cache-Control"])
        filtered = self.client.get(self.url, {"modality": "running"}).json()
        self.assertEqual(filtered["weeks"][-1]["minutes"], 30)
        self.assertEqual(filtered["count"], 1)

    def test_week_summary_uses_all_records_even_on_other_history_pages(self):
        CardioSession.objects.bulk_create([
            CardioSession(owner=self.owner, modality="running", performed_on=self.today, duration_minutes=3)
            for _ in range(21)
        ])
        CardioSession.objects.create(owner=self.owner, modality="walking", performed_on=date(2025, 12, 28), duration_minutes=12)
        CardioSession.objects.create(owner=self.owner, modality="cycling", performed_on=date(2024, 1, 1), duration_minutes=20)
        data = self.client.get(self.url, {"page": 2}).json()
        self.assertEqual(data["count"], 23)
        self.assertEqual([entry["performed_on"] for entry in data["results"]], ["2026-01-01", "2025-12-28", "2024-01-01"])
        self.assertEqual(data["weeks"][-1]["minutes"], 63)
        self.assertEqual(data["weeks"][-2]["minutes"], 12)
        self.assertEqual(sum(week["minutes"] for week in data["weeks"]), 75)

    def test_edit_and_delete_recalculate_totals_and_pace(self):
        created = self.write("post", self.url, self.running).json()
        detail = self.detail(created["id"])
        changed = self.write("put", detail, {
            **self.running, "modality": "walking", "duration_minutes": 12, "distance_km": "1.600",
        })
        self.assertEqual(changed.status_code, 200)
        self.assertEqual(changed.json()["pace_seconds_per_km"], 450)
        self.assertEqual(self.client.get(self.url).json()["weeks"][-1]["minutes"], 12)
        deleted = self.write("delete", detail, {})
        self.assertEqual(deleted.status_code, 200)
        self.assertEqual(deleted.json(), {"detail": "Registro excluído."})
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.assertEqual(self.client.get(self.url).json()["weeks"][-1]["minutes"], 0)

    def test_requires_authentication_and_csrf_and_isolates_accounts(self):
        self.assertEqual(APIClient().get(self.url).status_code, 403)
        self.assertEqual(self.client.post(self.url, self.running, format="json").status_code, 403)
        created = self.write("post", self.url, self.running).json()
        detail = self.detail(created["id"])
        self.assertEqual(self.client.put(detail, self.running, format="json").status_code, 403)
        self.assertEqual(self.client.delete(detail).status_code, 403)
        self.client.force_login(self.other)
        data = self.client.get(self.url).json()
        self.assertEqual(data["results"], [])
        self.assertEqual(data["weeks"][-1]["sessions"], 0)
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.assertEqual(self.write("put", detail, self.running).status_code, 404)
        self.assertEqual(self.write("delete", detail, {}).status_code, 404)
        self.assertEqual(CardioSession.objects.get(pk=created["id"]).owner, self.owner)

    def test_validation_and_no_pace_for_other_modalities_or_missing_distance(self):
        for overrides in (
            {"modality": "swimming"}, {"duration_minutes": 0}, {"duration_minutes": "2.5"},
            {"distance_km": "0"}, {"distance_km": "-5"}, {"distance_km": "1.2345"},
            {"performed_on": (self.today + timedelta(days=1)).isoformat()}, {"owner": self.other.pk},
        ):
            with self.subTest(overrides=overrides):
                self.assertEqual(self.write("post", self.url, {**self.running, **overrides}).status_code, 400)
        self.assertFalse(CardioSession.objects.exists())
        self.assertEqual(self.client.get(self.url, {"modality": "swimming"}).status_code, 400)
        for overrides in ({"modality": "cycling"}, {"distance_km": None}):
            response = self.write("post", self.url, {**self.running, **overrides})
            self.assertEqual(response.status_code, 201)
            self.assertIsNone(response.json()["pace_seconds_per_km"])
