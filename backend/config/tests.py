from unittest.mock import patch

from django.db import OperationalError
from django.test import TestCase
from django.urls import reverse


class HealthTests(TestCase):
    def test_health_is_public_and_returns_only_status(self):
        response = self.client.get(reverse("health"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_database_failure_returns_generic_response(self):
        with patch("config.health.connection.cursor", side_effect=OperationalError("segredo")):
            response = self.client.get(reverse("health"))
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"status": "unavailable"})

    def test_health_does_not_accept_writes(self):
        response = self.client.post(reverse("health"), {})
        self.assertEqual(response.status_code, 405)
